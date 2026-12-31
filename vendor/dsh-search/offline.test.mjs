import test from 'node:test';
import assert from 'node:assert/strict';
import {run} from './shiwen.mjs';
const order=['grok','tavily','exa','tinyfish','firecrawl'];
const opts={order,query:'test',keys:Object.fromEntries(order.map(id=>[id,'fixture']))};
const doc={title:'demo',url:'https://www.example.org/a',content:'reader',summary:'reader',snippet:'reader'};
const primary=async()=>({sources:[doc]});
const success=()=>Response.json({results:[doc]});
test('quick tries the first valid result',async()=>{
 const calls=[];
 const result=await run({...opts,mode:'quick'},{primary:async()=>{throw Error()},fetchImpl:async url=>{
  calls.push(url);return calls.length===1?Response.json({results:[]}):success()
 }});
 assert.equal(calls.length,2);assert.equal(result.items[0].provider,'exa');
});
test('deep sends independent queries in parallel',async()=>{
 let started=0;
 const result=await run({...opts,mode:'deep'},{primary,fetchImpl:async()=>{started++;await new Promise(r=>setTimeout(r,12));assert.equal(started,4);return success()}});
 assert.deepEqual(result.items.map(x=>x.provider),order)
});
test('verify with only one service varies intent',async()=>{
 const queries=[];
 await run({...opts,mode:'verify',order:['exa']},{fetchImpl:async(u,d)=>{queries.push(JSON.parse(d.body).query);return success()}});
 assert.equal(new Set(queries).size,2)
});
test('no other provider after all attempts fail',async()=>{
 const r=await run({...opts,mode:'quick',order:['exa','tinyfish']},{fetchImpl:async()=>new Response('error',{status:503})});
 assert.equal(r.items.length,0);assert.equal(r.logs.length,2)
});
test('key fallback hides secrets',async()=>{
 let calls=0;
 const r=await run({...opts,mode:'quick',order:['tavily'],keys:{tavily:'firstsecret,secondsecret'}},{fetchImpl:async()=>++calls===1?new Response('failure',{status:401}):success()});
 assert.equal(calls,2);assert.equal(r.items.length,1);assert.ok(!JSON.stringify(r).includes('secret'))
});
