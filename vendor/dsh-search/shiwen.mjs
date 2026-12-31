// Shiwen bridge. Upstream code in core/ is unmodified.
import {createSourceRouter} from './core/source-adapters.mjs';
import {runMcpSearch} from './core/mcp-search.mjs';
import {createGithubReader} from './core/github-read.mjs';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {readFileSync} from 'node:fs';
import {createInterface} from 'node:readline';
const file=n=>fileURLToPath(new URL(n,import.meta.url));
const failure=e=>/^[A-Z0-9_]{2,48}$/.test(e?.code)?e.code:'REQUEST_FAILED';
async function grok(d,query,signal){
 const executable=file('grok-search-rs.exe');
 if(createHash('sha256').update(readFileSync(executable)).digest('hex')!=='c6541de8cc3d08f9fb8086508c5fea0ee97ca143c17b2ec318c3795627fd3ce7')throw Error('binary');
 const envOverrides={GROK_SEARCH_API_KEY:d.keys.grok,GROK_SEARCH_MODEL:d.model,GROK_SEARCH_URL:d.endpoint,
  GROK_SEARCH_WEB_SEARCH:'true',GROK_SEARCH_X_SEARCH:String(d.x),GROK_SEARCH_AUTH_MODE:'api_key',
  GROK_SEARCH_EXTRA_SOURCES:'0',GROK_SEARCH_FALLBACK_SOURCES:'0',TAVILY_ENABLED:'false',EXA_ENABLED:'false',FIRECRAWL_ENABLED:'false',TINYFISH_ENABLED:'false'};
 return runMcpSearch({executable,configPath:file('isolated.toml'),envOverrides,signal,
   request:{query,maxResults:8},remainingMs:()=>30000});
}
async function github(d,fetchImpl,signal){
 const reader=createGithubReader({getState:()=>({enabled:true}),fetchImpl,maxChars:22000});
 const scope={sessionId:'shiwen',agentId:'public'};
 let cursor,content='',part,partial=false;
 try{
  for(let i=0;i<3;i++){
   part=await reader.read({url:d.query,scope,signal,...(cursor?{cursor}:{})});
   content+=part.content+'\n';cursor=part.nextCursor;partial=!!part.incomplete||part.hasMore;
   if(!part.hasMore||!cursor)break;
  }
  return {content:content.trim(),partial};
 }finally{reader.dispose()}
}
export async function run(d,{fetchImpl=fetch,primary=grok,signal=AbortSignal.timeout(60000)}={}){
 if(d.github)return github(d,fetchImpl,signal);
 const start=Date.now(),fast=d.mode==='quick',verify=d.mode==='verify';
 async function one(id,i){
  const t=Date.now(),q=!verify?d.query:(d.query+[' 官方 文档 规则',' 限制 例外 失败',' 实测 对比',' 争议 反例',' 更新 公告'][i%5]);
  const log={id,calls:0,attempts:[]};
  try{
   signal.throwIfAborted();
   let result;
   if(id==='grok'){
    log.calls++;
    result=await primary(d,q,signal);
   }else{
    const config={source_providers:[id],[id+'_enabled']:true,[id+'_api_key']:d.keys[id],fallback_sources:8};
    const router=createSourceRouter({getConfig:()=>config,fetchImpl:(...args)=>{log.calls++;return fetchImpl(...args)},budgetMs:14000});
    result=await router.search({query:q,maxResults:8,signal,remainingMs:()=>Math.max(1,54000-(Date.now()-start)),
     onCall:a=>log.attempts.push(a.result==='ok'?'OK':failure(a))});
   }
   const items=result.sources.filter(s=>{
    try{
     const u=new URL(s.url);
     return u.protocol==='https:'&&!u.username&&!u.password&&!u.port&&/^[a-z0-9.-]+\.[a-z]{2,63}$/i.test(u.hostname)&&!/[.](?:local|internal|localhost|test|invalid|lan|home)$/i.test(u.hostname)
    }catch{return false}
   }).map(s=>({title:s.title,url:s.url,text:s.snippet||'',provider:id}));
   return {items,log:{...log,ms:Date.now()-t,count:items.length,error:items.length?'':'EMPTY'}};
  }catch(e){return {items:[],log:{...log,ms:Date.now()-t,count:0,error:signal.aborted?'STOPPED':failure(e)}}}
 }
 let packs=[];
 if(fast){
  for(const id of d.order){
   if(signal.aborted||Date.now()-start>54000)break;
   const r=await one(id,0);packs.push(r);if(r.items.length)break;
  }
 }else{
  const ids=verify&&d.order.length===1?[...d.order,...d.order]:d.order;
  packs=await Promise.all(ids.map(one));
 }
 const items=[];
 for(let n=0;n<8;n++)for(const r of packs)if(r.items[n])items.push(r.items[n]);
 return {items,logs:packs.map(r=>r.log)};
}
if(process.argv[1]===file('shiwen.mjs')){
 const reader=createInterface({input:process.stdin,crlfDelay:Infinity});
 const stop=new AbortController();let started=false;
 reader.on('line',async line=>{
  if(started){stop.abort();return}
  started=true;
  try{
   const result=await run(JSON.parse(line),{signal:AbortSignal.any([stop.signal,AbortSignal.timeout(60000)])});
   process.stdout.write(JSON.stringify(result));
  }catch(e){process.stdout.write(JSON.stringify({error:failure(e)}))}
  finally{reader.close();process.stdin.unref()}
 });
}
