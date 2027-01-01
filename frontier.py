"""Persistent discovery graph. Objects, branches and site reads have separate lifetimes."""
import re,os,threading,time,json,contextlib,copy,random
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor,wait,FIRST_COMPLETED
from investigator import Engine,choices
from verification import public_search,canonical,clean,fp,identity,now,objects,prepare,public,query,sample,verdict
import model_bridge as model
import discovery
import live_sources as src
import study_policy
import retrieval
from github_source import valid as repository_name

model.PROMPTS['scout']='''从公开评论中的条件、反例、矛盾与意外现象中发现新问题，允许跨领域。原话是线索的来历，不能把假设写成事实。看不懂的残片不凑数。不必逐字保留关键词，可用别名、专业术语或失败情形扩展检索。只返回 {"clues":[{"id":"原文编号","quote":"该编号内逐字连续的6至160字原话","term":"简洁线索名","question":"究竟要解决哪个问题","hypothesis":true,"why":"哪些现象支持猜想，还缺什么","query":"适合公开检索的词组"}]}。推断必须标 hypothesis=true。最多8个问题，跳过作者账号、私密信息和网址。'''
EXACT=re.compile(r'(?<![a-zA-Z0-9])(?:[A-Z][a-zA-Z0-9]+(?:[.+-][\w-]+)?(?: [A-Z][a-zA-Z0-9]+)?|[a-z][a-z0-9]+[A-Z][A-Za-z0-9]+)(?![a-zA-Z0-9])')
TERMS=re.compile(r'(?:使用|直接用|换成|改用|提到|可以用|转到|试试|推荐|再用|听说|有个|通过)([\u4e00-\u9fff]{1,7}?(?:站|平台|协议|接口|服务|网关|框架|模型|插件|工具|系统|算法|引擎|应用|项目|软件|库|助手|市场|计划))|[「《【“]([^」》】”]{2,18})[」》】”]')
GENERIC={'白嫖','大羊毛','薅羊毛','免费开始使用','福利','羊毛','点击这里','教程','关注','体验一下','个人individual','http','https','api','cli','ai','token','tokens','app','key','free','com','www','url','open','pro','plus','max','id','cn','githubcom','tool','vip','api key','使用','标题','这个','那个','大家','免费','体验','人工智能','模型','视频','网站','工具','平台','一个','他们','接口','链接','用户','官方','免费token','openaiapi'}
def candidates(rows,limit=7):
    result=[];seen=set()
    for row in sorted(rows,key=lambda r:r['kind']!='comment'):
        if row['kind'] not in ('comment','post','article','transcript','asr','ocr','auto_caption','answer','channel'):continue
        text=row['body'][:3500]
        for regex in (TERMS,EXACT):
            for m in regex.finditer(text):
                term=(m.group(1) or m.group(2)) if regex==TERMS else m.group()
                if not useful(term) or canonical(term) in seen:continue
                if regex==TERMS and m.group(2):continue
                if regex==EXACT and row['kind']!='comment':continue
                if regex==EXACT and (len(term)<4 or not re.search('[a-z]',term)):continue
                if re.search(r'(?:https?://|@)\S*$',text[max(0,m.start()-80):m.start()]):continue
                seen.add(canonical(term))
                result.append((term,row,3 if regex==TERMS else 2 if row['kind']=='comment' else 1))
    return sorted(result,key=lambda x:-x[2])[:limit]
def useful(term):
    return bool(2<=len(term)<=42 and query(term) and canonical(term) not in GENERIC and not term.isdecimal() and not re.search(r'[\r\n@:/\\]|回复|账号|口令|密码|地址|加群|\d{6,}',term))
def relevant(rows,q,accepted=None):
    """Expand only from threads about the current object, even for off-topic discoveries."""
    needles=src.words(q)
    def strong(r):
        title=r.get('title') or ''
        v=canonical(q)
        if len(v)>=2 and v in canonical(title):return True
        words=src.words(title)
        return len(needles & words)>=max(1,(len(needles)+1)//2) if needles else False
    accepted=accepted or {}
    linked={(r['source'],r['thread']) for r in rows if strong(r) or r['thread'] in accepted.get(r['source'],())}
    return [r for r in rows if (r['source'],r['thread']) in linked or canonical(q) in canonical(r['body'])]
def context_for(j,b):
    # Disambiguate a short object locally. Never append private ranking context to a platform query.
    plan=b.get('plan') or {}
    goal=plan.get('why') or b.get('why') or ''
    subject=plan.get('label') or b['label']
    if (b.get('director') or {}).get('order'):
        subject=b['director']['group']
        goal=(b['director'].get('opens') or '')+' '+b['director']['why']
    public=j['topic'] if b.get('scope')=='map' and j['topic']!=subject else ''
    ref=b.get('ref') or {}
    quote=ref.get('quote','') if ref.get('source') in j['cfg']['sites'] else ''
    context=dict(subject=subject,study=public,goal=goal[:140],excerpt=retrieval.clean_preview(quote)[:96])
    notes=[x for x in b.get('preview',{}).get('refs',[]) if x['source'] in j['cfg']['sites']]
    if b.get('director',{}).get('order'):
        context['alsoCheck']=[x['label'] for x in j['front'] if x!=b and x.get('director',{}).get('group')==subject and (x.get('ref') or {}).get('source') in j['cfg']['sites']][:15]
    if notes:context['preliminary']=[(x.get('before','')+' '+x['quote']+' '+x.get('after','')).strip()[:160] for x in notes]
    return context

def useful_query(q):
    return len(canonical(q))>=2 and canonical(q) not in GENERIC and not re.search(r'(?:密钥|密码|验证码|口令)\\s*[:：=]',q)
def moment():return time.time_ns()//1000
def edge(row,term):
    body=row.get('body') or row.get('text','')
    i=body.lower().find(term.lower())
    if i<0:return None
    return dict(key=row.get('key') or identity(row),quote=body[max(i-40,0):i+len(term)+60],url=row['url'],
        source=row['source'],kind=row['kind'],title=row['title'],second=row.get('second',row.get('start')),part=row.get('part'))

from interest import Interest
import lead_priority
from collaboration import Team
from decision_agent import Decisions
from association import Associations
class Frontier(Associations,Interest,Engine):
    parallel_limit=3
    def __init__(self,*a,**kw):
        super().__init__(*a,**kw)
        self.team=Team(self)
        self.decisions=Decisions(self)
        self.sites={s:threading.Lock() for s in src.DOMESTIC+src.ABROAD}
        self.init_links()
        self.judge=ThreadPoolExecutor(1,thread_name_prefix="interest")
        self.interest="";self.filters=None;self.signature=None
        self.models=threading.BoundedSemaphore(2)
        self.pools={k:ThreadPoolExecutor(3,thread_name_prefix=k) for k in ('study','world')}
        self.lanes={}
        self.readers=ThreadPoolExecutor(9,thread_name_prefix='source')
        self.turn=0;self.live={};self.waits={};self.views={};self.profile_rev=0
        for j in self.jobs.values():
            if 'front' not in j:self.migrate(j)
            for fact in j['findings']:
                for version in [fact,*fact.get('versions',[]),fact.get('pending',{})]:
                    if version.get('state')=='有独立印证' and not version.get('full_support'):
                        version['state']='部分印证'
            for x in j['front']:
                if x['status'] in ('ready','review') and x['ref'] and not x['rnd'] and (not useful(x['label']) or re.search(r'[→➜》]',x['label'])):x.update(status='ignored',hint='非独立对象')
            j['filtering']=False;j['directing']=False
            self.scope(j)
            for b in j['front']:
                if b.get('userHold'):b.update(status='held',hint='你已暂停这条线索')
                elif b['status']=='running':b['status']='ready'
            if j['status']=='queued':j['status']='running'
            lead_priority.refresh_queue(self,j)
    def blank(self,j):
        j.update(front=[],crossings=[],leadVersion=1,status='running',runs=0,quiet=0,pulse=0,batch=0)
    def migrate(self,j):
        self.blank(j)
        j['cfg']['searches']=50
        for i,a in enumerate(j['routes'],1):
            docs=self.read_round(j['id'],i)
            t=a['label'] if a.get('ref') else j['topic']
            ref=a.get('ref')
            if ref:
                doc=self.doc(ref['key']);ref=edge(doc,t)
            b=self.add(j,t,a['q'],a['parent'],a['why'],ref,a['id'])
            if not b:continue
            b.update(rnd=i,done=list(j['cfg']['sites']),status='ready',stage='extract',depth=i-1)
            for term,r,rank in candidates(docs):
                self.add(j,term,term,b['id'],'原文出现的新事物',edge(r,term),priority=rank+2)
        j.pop('active',None);j['queue']=[];j['hint']='已恢复原始材料和新线索'
        j['findings']=[f for f in j['findings'] if not f.get('raw')]
        self.save(j)
    def read_round(self,jid,rnd):
        return self.rows({'id':jid,'round':rnd})
    def add(self,j,name,q,parent,why,ref=None,key=None,priority=2):
        name=clean(name,80);q=query(q)
        if not q or not name or (ref and re.search(r'[→➜》]|账户设置|免费开始使用',name)):return
        label=canonical(name)
        if ref and not useful(name):return
        match=next((x for x in j['front'] if canonical(x['label'])==label or canonical(x.get('rawLabel',''))==label or canonical(x['q'])==canonical(q)),None)
        if match:
            if (ref and match.get('decision')=='watch' and match['status']=='archive' and not match['rnd']
                and ref.get('source') in j['cfg']['sites'] and ref.get('url')
                and ref.get('url') not in {match['ref'].get('url'),*match.get('rechecks',[])}
                and len(match.get('rechecks',[]))<2):
                match.setdefault('rechecks',[]).append(ref['url'])
                match['newRef']=ref
                self.reset_rating(match)
                self.log(j,'新出处触发重评 · '+match['label'])
            if ref and match['parent']!=parent and match['id']!=parent:
                pair=dict(parent=parent,to=match['id'],ref=ref)
                if not any(p['parent']==parent and p['to']==match['id'] for p in j['crossings']):j['crossings'].append(pair)
            if priority>match['priority'] and match['status'] in ('ready','review'):match['priority']=priority
            return
        depth=next((x['depth']+1 for x in j['front'] if x['id']==parent),0)
        b=dict(id=key or 'r'+fp(j['id'],label),parent=parent,label=name,q=q,why=clean(why,210),ref=ref,
            depth=depth,priority=priority,created=moment(),stage='search',status='review' if ref else 'ready',done=[],rnd=0,attempts=0,delay=0,
            hint='等待相关性判断' if ref else '待探索',matches=0)
        b['scope']='world' if j['auto'] or any(r['id']==parent and r.get('scope')=='world' for r in j['front']) else 'map'
        j['front'].append(b)
        return b
    def launch(self,id,topic,settings,track,focus='',parent='root',auto=False,*,handoff=None,guide_calls=None,study_calls=None):
        if not re.fullmatch('[a-zA-Z0-9_-]{2,80}',id) or not re.fullmatch('[a-zA-Z0-9_-]{1,100}',parent):raise ValueError('编号无效')
        cfg=choices(settings)
        with self.lock:
            j=self.jobs.get(id)
            fresh=not j
            if study_calls is not None and (not fresh or type(study_calls)!=int or not 1<=study_calls<=100000 or handoff or guide_calls or auto):
                raise ValueError('仅新建普通课题可指定 1 至 100000 次后续探索上限')
            if guide_calls and not fresh:raise ValueError('该课题已存在，请勿重复创建')
            if not j:
                j=self.new(id,topic,cfg,track,focus,parent,auto,publish=not handoff);self.blank(j)
            if study_policy.cause(j):raise ValueError('已达到停止条件，请先调整本题的探索设置')
            j.update(cfg=cfg,status='running',track=bool(track),hint='分配并行探索任务')
            if focus or not j['front']:
                seed=query(focus or topic)
                if not seed:raise ValueError('请用可公开检索的关键词')
                b=self.add(j,focus or topic,seed,parent,'你指定的探索起点',priority=12)
                if b and fresh and not auto:b['firstTurn']=True
                if b and fresh and not focus and cfg['ai'] and not ('github' in cfg['sites'] and repository_name(seed)):b['stage']='seed'
                if not b:
                    for x in j['front']:
                        if canonical(x['label'])==canonical(focus or topic) and x['status']!='running':
                            self.again(x);x.update(priority=12,manual=True)
            elif not any(b['status'] in ('running','ready') for b in j['front']):
                for b in j['front']:
                    if b['status']=='waiting':b.update(status='ready',delay=0)
                if not any(b['status'] in ('ready','review','pending','held') for b in j['front']):
                    eligible=[b for b in j['front'] if b['status']=='complete' and discovery.can_start(b)]
                    if eligible:self.again(eligible[-1])
            if study_calls:
                study_policy.configure(j,dict(calls=study_calls))
            if guide_calls:
                study_policy.configure(j,dict(calls=guide_calls,quiet=2,until=now()+600))
                self.log(j,'新手调查 · 限制本题后续探索，十分钟后自动暂停')
            if handoff and fresh:
                study_policy.configure(j,dict(calls=handoff['cap'],quiet=3))
                j['front'][0].update(why=handoff['why'],roamOrigin=handoff['origin'])
                self.log(j,'巡游移交 · '+handoff['origin']['title'])
                self.jobs[id]=j
            self.save(j);self.wake.set()
            return j
    def again(self,b):
        b.pop('firstTurn',None)
        b.pop('selectedThreads',None)
        b.update(status='ready',stage='search',delay=0,done=[],rnd=0,matches=0,attempts=0,hint='等待复查')
        b.pop('material',None)
        if b.get('bridge'):
            h=b['bridge']
            if h.get('checked') and h['rounds']:h.setdefault('evidenceRounds',list(h['rounds']))
            h.update(attempt=0,rounds=[]);b['q']=h['queries'][0]
    def still(self,j,b):
        return not b.get('userHold') and self.enabled(j) and b['status']=='running' and self.jobs.get(j['id']) is j
    def signal(self,j,b,text):
        with self.lock:
            if not self.still(j,b):raise InterruptedError
            b['hint']=text;j['hint']=b['label']+' · '+text;self.save(j)
    def ask(self,j,b,kind,data):
        with self.models:
            from work_sessions import route_key
            import roam_preflight
            with self.lock:
                if not self.still(j,b):raise InterruptedError
                origin=roam_preflight.trace_origin(self,j,b) if kind in ('plan','select_hits','mine','scout') else None
                if origin:data=dict(data,priorObservation=origin)
            def valid():
                return self.still(j,b) and (not origin or origin==roam_preflight.trace_origin(self,j,b))
            with model.charging(model.lane_for(j,b)),model.working(route_key(j,b)):
                result=self.team.call(kind,data,j['cfg']['limit'],j=j,route=b,valid=valid)
        if not self.still(j,b):raise InterruptedError
        if 'error' in result:
            error=result['error']
            if error.startswith(('本题探索次数已用完','已到本题截止时间')):
                with self.lock:
                    if self.still(j,b):study_policy.enforce(self,j)
                raise InterruptedError
            if '额度' in error:
                with self.lock:
                    if model.budget(j['cfg']['limit'])['remaining']==0 and not any(x.get('firstTurn') and x['status']=='running' for x in j['front']):self.wait_budget(j)
                raise InterruptedError
            raise RuntimeError(error)
        return result['value']
    def read_site(self,j,b,s,selection=None):
        with self.sites[s]:
            if not self.still(j,b) or s not in j['cfg']['sites']:return
            started=moment()
            with self.lock:
                prior={r['thread'] for r in j['seen'] if r['site']==s}
                if b.get('reviewFinding'):
                    target=next((f for f in j['findings'] if f['id']==b['reviewFinding']),None)
                    if target:prior.difference_update(r.get('thread') for r in target['support'] if r.get('source')==s)
                context=context_for(j,b)
                focus=context['subject'] if b.get('plan') else (context['excerpt'] or context['study'])
                cfg=dict(j['cfg'],_focus=focus[:65])
                if selection is None:
                    cfg['_discover']=True
                else:
                    chosen,lookup=selection
                    cfg.update(_selection=chosen,_lookup=lookup)
            try:
                result=self.reader.fetch(s,b['q'],cfg,lambda:self.still(j,b) and s in j['cfg']['sites'],lambda x:self.signal(j,b,x),prior)
            except InterruptedError:return
            except Exception as e:result={'rows':[],'log':[dict(site=s,q=b['q'],read='访问中断',error=type(e).__name__,n=0)],'errors':[type(e).__name__]}
            with self.lock:
                if not self.still(j,b) or s not in j['cfg']['sites']:return
                if 'candidates' in result:return result
                rr=result['rows']
                if selection is not None:
                    if not result['log']:result['log']=list(lookup)
                    b.setdefault('selectedThreads',{})[s]=list(dict.fromkeys(r['thread'] for r in rr))
                    self.log(j,src.LABEL[s]+' · '+str(lookup[0].get('sample',len(chosen)))+' 条候选 → 选中 '+str(len(chosen))+' 条 → 取得 '+str(len(rr))+' 段')
                    result['log'][0].update(opened=result.get('opened',len({r['thread'] for r in rr})),chosen=len(chosen))
                self.store({'id':j['id'],'round':b['rnd']},rr)
                j['reads'].extend(dict(v,at=now(),started=started,ended=moment(),route=b['id'],round=b['rnd']) for v in result['log'])
                j['reads']=j['reads'][-600:]
                j['count']+=len(rr);j['spent']+=1;b['matches']+=len(rr);b['done'].append(s)
                for t in set(d['thread'] for d in rr)-prior:j['seen'].append({'site':s,'thread':t})
                if j['cfg']['ai'] and not b.get('bridge'):
                    for term,row,rank in candidates(relevant(rr,b['q'],b.get('selectedThreads')),3):
                        if row['kind']=='comment' and rank>=2:
                            self.add(j,term,term,b['id'],'评论中的新对象',edge(row,term),priority=7 if rank==3 else 5)
                    self.wake.set()
                self.log(j,b['label']+' / '+src.LABEL[s]+' · 取得 '+str(len(rr))+' 条 '+','.join(result['errors']))
                self.save(j)
    def seed(self,j,b):
        self.signal(j,b,'规划互补的调查路线')
        try:
            out=self.ask(j,b,'plan',dict(topic=j['topic']))
        except RuntimeError:
            out={}
        routes=[]
        for item in objects(out.get('routes')) if isinstance(out,dict) else []:
            raw=item.get('query')
            if not isinstance(raw,str) or len(raw)>90:continue
            q=query(raw)
            if not q or not useful_query(q) or retrieval.redundant(q,[v['query'] for v in routes]):continue
            label=clean(item.get('label'),40) if isinstance(item.get('label'),str) else ''
            label=label if query(label) and label!=j['topic'] else q
            if canonical(label) in {canonical(t['label']) for t in routes}:label=q
            routes.append(dict(query=q,label=label,why=clean(item.get('why'),135)))
            if len(routes)>=4:break
        with self.lock:
            if not self.still(j,b):raise InterruptedError
            if routes:
                b.update(q=routes[0]['query'],plan=routes[0],why=routes[0]['why'])
                for i,item in enumerate(routes[1:],1):
                    child=self.add(j,item['label'],item['query'],'root',item['why'],priority=12-i)
                    if not child:
                        child=next((a for a in j['front'] if a.get('carried') and a['status']=='review' and
                                    (canonical(a['label'])==canonical(item['label']) or canonical(a['q'])==canonical(item['query']))),None)
                        if not child:continue
                        child['priorRef']=child.pop('ref')
                        child.pop('carried',None)
                        child.update(ref=None,parent='root',depth=0,label=item['label'],q=item['query'],
                                     why=item['why'],status='ready',hint='待探索',priority=12-i)
                    child['plan']=item
                    # All bounded initial directions answer the same user request. Mined children never inherit this.
                    if b.get('firstTurn'):child['firstTurn']=True
                count=sum(bool(x.get('plan')) for x in j['front'])
                self.log(j,'首轮规划 · '+str(count)+' 路 · '+' / '.join(x['q'] for x in j['front'] if x.get('plan')))
            else:
                self.log(j,'规划没有返回有效方向，保留原始检索词')
            b['stage']='search'
            self.save(j);self.wake.set()

    def select_and_read(self,j,b,batches):
        """Release site locks before one model call shared by all platforms in this branch."""
        if not batches:return
        with self.lock:
            if not self.still(j,b):raise InterruptedError
            batches={s:v for s,v in batches.items() if s in j['cfg']['sites']}
            limit=j['cfg'].get('depth',3)
        if not batches:return
        picks={}
        if j['cfg']['ai']:
            count=sum(len(v['candidates']) for v in batches.values())
            self.signal(j,b,'复核 '+str(len(batches))+' 个平台的 '+str(count)+' 条候选')
            try:
                packet=dict(query=b['q'],purpose=context_for(j,b),limit=limit,
                    platforms={s:retrieval.previews(v['candidates']) for s,v in batches.items()})
                out=self.ask(j,b,'select_hits',packet)
                if isinstance(out,dict) and isinstance(out.get('picks'),dict):picks=out['picks']
            except RuntimeError:
                # Selection is optional. The normal quota and cancellation exceptions still propagate.
                pass
        todo=[]
        with self.lock:
            if not self.still(j,b):raise InterruptedError
            for s,v in batches.items():
                if s not in j['cfg']['sites']:continue
                options,reviewed=retrieval.pick(v['candidates'],picks.get(s),limit)
                lookup=v['log']
                lookup[0].update(reviewed=reviewed,chosen=len(options),opened=0)
                if not options:
                    j['reads'].extend(dict(x,at=now(),started=moment(),ended=moment(),route=b['id'],round=b['rnd']) for x in lookup)
                    j['reads']=j['reads'][-600:]
                    b['done'].append(s);j['spent']+=1
                    self.log(j,src.LABEL[s]+' · 本轮候选不相关，未读取正文')
                    self.save(j)
                else:
                    todo.append(self.readers.submit(self.read_site,j,b,s,(options,lookup)))
        for f in todo:f.result()

    def collect(self,j,b):
        with self.lock:
            if not self.still(j,b):raise InterruptedError
            if not b['rnd']:j['round']+=1;b['rnd']=j['round']
            self.save(j)
        sites=[v for v in j['cfg']['sites'] if v not in b['done']]
        sites=sites[b['rnd']%len(sites):]+sites[:b['rnd']%len(sites)] if sites else []
        fs=[self.readers.submit(self.read_site,j,b,s) for s in sites]
        if fs:
            wait(fs)
            batches={s:batch for s,f in zip(sites,fs) if (batch:=f.result())}
            self.select_and_read(j,b,batches)
        if not self.still(j,b):raise InterruptedError
        if j['cfg'].get('group') and not j.get('private_checked') and b['depth']==0 and b is j['front'][0]:
            with self.sites.setdefault('qq',threading.Lock()):
                try:
                    group=j['cfg']['group']
                    results=self.reader.group(group,b['label'])
                    if group==j['cfg'].get('group'):j['private']=results
                except Exception:self.log(j,'未能读取本地授权群，跳过')
                j['private_checked']=True
        with self.lock:
            if not self.still(j,b):raise InterruptedError
            if not b.get('bridge'):b['stage']='extract'
            self.save(j)
    def propose_inquiry(self,j,parent,item,row,why='',priority=7,*,citation=False):
        """Bind the suggestion to a passage. Its search wording may be entirely new."""
        if not row or row.get('source') not in j['cfg']['sites']:return
        name=item.get('term')
        if not public_search(name) or not useful(name):return
        name=name.strip()
        q=item.get('query') or name
        if not public_search(q) or not useful_query(q):return
        text=row.get('quote') if citation else row.get('body') or row.get('text')
        if not text:return
        quote=item.get('quote')
        if quote is not None:
            if not isinstance(quote,str):return
            quote=quote.strip()
            if not 6<=len(quote)<=160 or quote not in text:return
        elif name.casefold() not in text.casefold():return
        proof=edge(dict(row,body=text),quote or name)
        if not proof:return
        if quote:proof['quote']=quote
        question=item.get('question') or ''
        if not isinstance(question,str) or len(question)>180:return
        question=retrieval.clean_preview(question)
        inferred=item.get('hypothesis') is True or name.casefold() not in (quote or text).casefold()
        if inferred and not question:return
        reason=clean(item.get('why') or why,180)
        if inferred:reason='假设待核实 · '+(reason or question)
        old=next((a for a in j['front'] if canonical(a['label'])==canonical(name)),None)
        if old:
            # Enrich the tokenizer's suggestion, never overwrite edited/ranked work.
            if (old['status']=='review' and old.get('ref') and old['ref'].get('key')==proof['key']
                and not any(old.get(k) for k in ('inquiry','manual','userHold','director','queueEdit','rawLabel'))
                and old['q']==old['label'] and (question or q!=name)
                and not any(a is not old and canonical(a['q'])==canonical(q) for a in j['front'])):
                old.update(q=clean(q),why=reason or old['why'],ref=proof)
                old.update(inquiry=dict(question=question,query=clean(q)),hypothesis=inferred)
                return
        x=self.add(j,name,q,parent,reason,proof,priority=priority)
        if x and (question or q!=name or inferred):
            x.update(inquiry=dict(question=question,query=clean(q)),hypothesis=inferred)
        return x

    def route(self,j,b,items,index):
        n=0
        for item in items:
            row=index.get(str(item.get('id')))
            if not row:continue
            x=self.propose_inquiry(j,b['id'],item,row,priority=9 if row['kind']=='comment' else 7)
            n+=int(bool(x))
        return n
    def hierarchy(self,j):
        with self.lock:
            sites=set(j['cfg']['sites'])
            labels=[tuple(f['path'][:3]) for t in self.jobs.values() for f in t['findings']
                if f.get('path') and f.get('relevance') in ('direct','adjacent') and not f.get('raw')
                and all(a['source'] in sites for a in f['support'])]
        return list(dict.fromkeys(labels))[:40]
    def verify_branch(self,j,b,docs):
        if not self.still(j,b):raise InterruptedError
        docs=[r for r in docs if r['source'] in j['cfg']['sites']]
        all_docs=docs
        docs=relevant(docs,b['q'],b.get('selectedThreads'))
        samples=sample(docs,b['q'],max(17,min(30,2*len({(r['source'],r['thread']) for r in docs}))),root=self.root)
        if not samples:
            with self.lock:
                failed=any(x['round']==b['rnd'] and x['error'] for x in j['reads'])
                if not self.still(j,b):raise InterruptedError
                if failed and b['attempts']<2:
                    retry={x['site'] for x in j['reads'] if x['round']==b['rnd'] and x['error']}
                    b.update(stage='search',done=[s for s in b['done'] if s not in retry],delay=now()+600,status='waiting',hint='来源暂不可用，待重试',attempts=b['attempts']+1)
                else:
                    b.update(stage='complete',status='complete',hint='未找到可读正文，保留缺口')
                    if b.get('reviewFinding'):
                        import knowledge_life
                        knowledge_life.finish_review(j,b,None,[],failed)
                self.save(j)
            return
        if b['stage']=='extract':
            with self.lock:
                for term,row,rank in (candidates(docs) if j['cfg']['ai'] else []):
                    self.add(j,term,term,b['id'],'从原始材料发现',edge(row,term),priority=rank+2)
                self.save(j);self.wake.set()
            if not j['cfg']['ai']:
                self.raw(j,b,samples);b.update(status='complete',stage='complete',hint='已保存原文，未启用模型');return
            self.signal(j,b,'从正文和评论提取新对象')
            plan=self.ask(j,b,'mine',dict(rootQuestion=j['topic'] if b.get('scope')=='map' else b['label'],topic=b['label'],direction=b['q'],objective=b.get('inquiry',{}).get('question') or b.get('plan',{}).get('why',''),hypothesis=bool(b.get('hypothesis')),hierarchy=self.hierarchy(j),sources=public(samples)))
            with self.lock:
                count=self.route(j,b,objects(plan.get('next'))[:6],{str(k):x for k,x in enumerate(samples,1)})
                b.update(stage='scout',material=plan)
                self.log(j,b['label']+' · 原文定位新增 '+str(count)+' 条线索');self.save(j);self.wake.set()
        if b['stage']=='scout':
            others=[r for r in all_docs if r['kind']=='comment' and identity(r) not in {v['key'] for v in samples}]
            if others:
                self.signal(j,b,'独立检查评论里的新事物')
                catalog=sample(others,b['q'],36,root=self.root)
                out=self.ask(j,b,'scout',dict(object=b['label'],comments=[dict(id=str(i),text=v['text'][:235]) for i,v in enumerate(catalog,1)]))
                with self.lock:self.route(j,b,objects(out.get('clues'))[:8],{str(i):dict(v,text=v['text'][:235]) for i,v in enumerate(catalog,1)})
            with self.lock:b['stage']='audit';self.save(j);self.wake.set()
        if not self.still(j,b):raise InterruptedError
        plan=b.get('material',{})
        with self.lock:
            earlier=[f for f in j['findings'] if f['route'] in (b['id'],b['parent']) and not f.get('raw')
                     and all(a['source'] in j['cfg']['sites'] for a in f['support']+f['against'])]
            earlier.sort(key=lambda f:src.score(b['label'],{'body':f['statement']}))
            if b.get('reviewFinding'):
                earlier.sort(key=lambda f:f['id']==b['reviewFinding'])
            proposed,index=prepare(samples,plan,earlier[-2:])
        reviews={}
        if proposed:
            self.corroborate(j,proposed,index)
            self.signal(j,b,'核实不同来源、转述与反例')
            out=self.ask(j,b,'audit',{'claims':proposed,'sources':public(index.values())})
            reviews={x['index']:x for x in objects(out.get('reviews')) if type(x.get('index'))==int}
        with self.lock:
            if not self.still(j,b):raise InterruptedError
            gained=0
            reviewed=None
            for i,c in enumerate(proposed):
                if i not in reviews:continue
                f=verdict(c,reviews[i],index)
                if f:
                    if i<len(proposed)-len(earlier[-2:]) and not any(x['key'] in {s['key'] for s in samples} for x in f['support']):continue
                    gained+=int(self.record(j,b,f))
                    if f.get('id')==b.get('reviewFinding'):reviewed=f
            if b.get('reviewFinding'):
                import knowledge_life
                knowledge_life.finish_review(j,b,reviewed,samples)
            b['summary']=clean(plan.get('summary'),250)
            b.pop('material',None)
            b.update(stage='complete',status='complete',hint=f'核查 {len(proposed)} 条 · 新增 {gained} 条',finished=now())
            j['runs']+=1
            if 'studyPolicy' in j:
                p=j['studyPolicy'];p['idle']=0 if gained else p['idle']+1
            self.log(j,b['label']+' · '+b['hint']);self.save(j)
    def raw(self,j,b,samples):
        with self.lock:
            for x in samples[:2]:
                self.record(j,b,dict(name=b['label'],domain='待整理',group='本地原文',statement=x['text'][:125],
                    support=[{**x,'quote':x['text'][:125]}],against=[],state='待独立核实',why='未完成模型核查',at=now(),raw=True))
    def advance(self,j,b):
        try:
            if b['stage']=='preview':return self.preview_lead(j,b)
            if b.get('bridge'):return self.research_return(j,b)
            if b['stage']=='seed':self.seed(j,b)
            if b['stage']=='search':self.collect(j,b)
            if not self.still(j,b):raise InterruptedError
            self.verify_branch(j,b,self.read_round(j['id'],b['rnd']))
        except InterruptedError:pass
        except Exception as e:
            if getattr(self,'debug',False):
                import traceback
                traceback.print_exc()
            with self.lock:
                error=str(e)[:65] if type(e)==RuntimeError else type(e).__name__
                b.update(status='waiting',attempts=b['attempts']+1,hint='待重试 · '+error,delay=now()+min(3600,90*(1+b['attempts'])))
                if b['rnd'] and b['attempts']==1 and not b.get('bridge'):
                    self.raw(j,b,sample([r for r in self.read_round(j['id'],b['rnd']) if r['source'] in j['cfg']['sites']],b['q'],2))
                if self.enabled(j):j['hint']=b['hint']
                self.log(j,b['label']+' · '+b['hint'])
        finally:
            with self.lock:
                if b.get('userHold'):b.update(status='held',hint='你已暂停这条线索')
                elif b['status']=='running':b['status']='ready'
                if self.jobs.get(j['id']) is j:self.save(j)
                self.wake.set()
    def choose(self,j,lane=None):
        if j.get('directing'):return
        ready=[b for b in j['front'] if not b.get('userHold') and b['status']=='ready' and discovery.allowed(b) and (not b['ref'] or self.interest or b.get('manual')) and (not b['ref'] or b.get('manual') or b['stage']=='preview' or b.get('relation') in ('direct','adjacent')) and (j['id'],b['id']) not in self.live]
        if lane:ready=[b for b in ready if model.lane_for(j,b)==lane]
        if not ready:return
        # Reserve at most one concurrent return so regular exploration keeps moving.
        returning=any(b.get('bridge') and b['status']=='running' for t in self.jobs.values() for b in t['front'])
        normal=[b for b in ready if not b.get('bridge') or b.get('manual')]
        if returning:ready=normal
        if any(b['stage']=='preview' and b['status']=='running' for t in self.jobs.values() for b in t['front']):
            ready=[b for b in ready if b['stage']!='preview' or b.get('manual')]
        if not ready:return
        if any(b.get('director',{}).get('agent')=='decision_agent' for b in ready):return max(ready,key=lambda b:self.rank(j,b))
        highest=max(self.rank(j,b)[:2] for b in ready)
        ready=[b for b in ready if self.rank(j,b)[:2]==highest]
        previews=[b for b in ready if b['stage']=='preview' and not b.get('manual')]
        if previews:
            rest=[b for b in ready if b['stage']!='preview' or b.get('manual')]
            if rest:
                # Keep one occasional slot for unfamiliar objects without blocking normal research.
                due=j['batch']-j.get('lastPreview',-3)>=3
                ready=previews if due and not any(self.rank(j,b)[0] or b.get('bridge') for b in rest) else rest
        if not ready:return
        # Every fourth preview within a lane goes to the oldest unresolved item.
        # This also gives a term with no local matches a bounded chance to be understood.
        if all(b['stage']=='preview' and not b.get('manual') for b in ready):
            if j.get('previewTurns',{}).get(lane or 'all',0)%4==3:
                return min(ready,key=lambda b:b['created'])
        return max(ready,key=lambda b:self.rank(j,b))
    def dispatch(self):
        with self.lock:
            for k,f in list(self.live.items()):
                if f.done():del self.live[k];self.lanes.pop(k,None)
            if self.signature is None or self.exit.is_set() or not self.host_alive():return
            wallet=model.budget(self.prefs.get('limit') or next((j['cfg']['limit'] for j in self.jobs.values()),500))
            stopped=wallet.get('traceStopped')
            if wallet['shared'] and not stopped:self.schedule_links()
            for j in self.jobs.values():
                if stopped:continue
                if j['status']!='paused' and study_policy.enforce(self,j):continue
                if j['status']=='quota' and now()>=j['delay']:j['status']='running';self.save(j)
                if j['status']=='done' and j['track'] and now()>=j['delay']:
                    finished=[b for b in j['front'] if b['status']=='complete' and discovery.can_start(b)]
                    if any(b['status']=='ready' and discovery.allowed(b) for b in j['front']):
                        j['status']='running';self.save(j)
                    elif finished:
                        import knowledge_life
                        revisit=knowledge_life.select(j,finished)
                        if revisit:
                            branch,fact=revisit
                            branch['reviewFinding']=fact['id']
                            fact['life']['scheduled']=now()
                            self.again(branch)
                            branch['hint']='追踪复查 · '+fact['name']
                        else:self.again(min(finished,key=lambda x:x.get('finished',0)))
                        j['status']='running';self.save(j)
                if not self.enabled(j):continue
                if self.signature is None:continue
                if j.get("signature")!=self.signature:self.rescreen(j)
                self.upgrade_ratings(j)
                self.compare_queue(j)
                for b in j['front']:
                    if b['status']=='pending' and not self.decisions_eligible(j,b):
                        b.update(status='archive',decision='watch',hint='来源或权限已变化，暂存待复查')
                        self.save(j)
                if not self.team.policy['enabled']:
                    for b in j['front']:
                        if b['status']=='pending':
                            if b.get('rating'):
                                import lead_value
                                self.apply_rating(b,b['rating'],lead_value.decide(b['rating'],self.can_preview(j,b)))
                            else:self.reset_rating(b)
                else:
                    for b in j['front']:
                        if b['status']=='ready' and not (b.get('reviewFinding') or b.get('director') or b.get('rnd') or b.get('bridge') or b.get('preview') or b.get('plan')) and self.decisions_eligible(j,b):
                            from decision_agent import wait
                            wait(b);self.save(j)
                if not (j.get('goalId') and j['front'] and j['front'][0]['stage']=='seed'):
                    self.screen_batch(j,wallet)
                    # Pending candidates are compared across all active jobs below.
                for b in j['front']:
                    if b['status']=='waiting' and now()>=b['delay']:b['status']='ready'
                if study_policy.check_pending(j):self.save(j)
                self.team.plan(j)
                if not self.team.pending(j) and not self.team.held(j) and not self.link_pending(j) and not any(b['status'] in ('running','ready','waiting','review','pending','held') for b in j['front']) and not any(not f.get('relevance') for f in j['findings']):
                    j.update(status='done',delay=now()+60*j['cfg']['interval'],hint='现有线索已走完'+('，等待复查' if j['track'] else ''))
                    self.save(j)
            if not stopped:self.decisions.schedule(wallet)
            while len(self.live)<self.parallel_limit:
                options=[]
                for j in self.jobs.values():
                    if not self.enabled(j) or j.get('directing'):continue
                    if study_policy.enforce(self,j):continue
                    choices=[b for lane in (('question',) if stopped else ('question','study','background')) if (b:=self.choose(j,lane))]
                    work=None if stopped else self.team.choice(j)
                    if work:choices.append(work)
                    for b in choices:
                        lane=model.lane_for(j,b)
                        if not j['cfg']['ai'] or model.available(wallet,lane):
                            options.append((j,b,'world' if lane=='background' else 'study'))
                    if not stopped and not any(t is j for t,_,_ in options) and not j.get('filtering') and not any(k[0]==j['id'] for k in self.live):
                        has_pending=any(b['status'] in ('review','pending') for b in j['front']) or any(not f.get('relevance') for f in j['findings'])
                        if choices or (has_pending and not wallet['shared']):
                            if self.pending_reviews(j,wallet):continue
                            self.wait_budget(j)
                if not options:break
                used=self.workload()
                target=self.prefs.get('studySlots',2)
                def priority(option):
                    j,b,group=option
                    slots=target if group=='study' else 3-target
                    return (used[group]<slots,model.lane_for(j,b)=='question',-used[group]/slots,self.rank(j,b))
                j,b,group=max(options,key=priority)
                j['pulse']=moment();j['batch']+=1
                if 'work' in b:
                    task=b['work'];key=(j['id'],task['id'])
                    self.team.prepare(j,task)
                    self.lanes[key]=group
                    self.live[key]=self.pools[group].submit(self.team.execute,j,task)
                    continue
                if b['stage']=='preview':
                    j['lastPreview']=j['batch']
                    lane=model.lane_for(j,b)
                    turns=j.setdefault('previewTurns',{})
                    turns[lane]=turns.get(lane,0)+1
                    b.update(status='running',started=moment(),hint='预探索 · 准备补查')
                    self.log(j,'预探索 · '+b['label'])
                else:
                    b.update(status='running',started=moment(),hint='准备并行读取' if b['stage']=='search' else '继续核查')
                    self.log(j,'探索 · '+b['label']+' → '+b['q'])
                self.save(j)
                key=(j['id'],b['id'])
                self.lanes[key]=group
                self.live[key]=self.pools[group].submit(self.advance,j,b)
    def workload(self):
        return {g:sum(v==g for v in self.lanes.values()) for g in self.pools}
    def wait_budget(self,j):
        import datetime as dt
        j.update(status='quota',hint='等待探索额度，次日零点恢复',delay=int(time.mktime((dt.date.today()+dt.timedelta(days=1)).timetuple())))
        self.save(j)
    def loop(self):
        while not self.exit.is_set():
            self.wake.clear()
            try:
                self.dispatch()
                if getattr(self,'check_minds',None):
                    with self.lock:self.check_minds()
            except Exception as e:
                self.fault=type(e).__name__
            self.wake.wait(3)
    def start(self):
        with self.lock:
            if not self.runner or not self.runner.is_alive():
                self.runner=threading.Thread(target=self.loop,daemon=True,name='frontier')
                self.runner.start()
    def close(self):
        self.exit.set();self.wake.set()
        if self.runner:self.runner.join(timeout=5)
        self.decisions.close()
        self.linker.shutdown(wait=True)
        self.judge.shutdown(wait=True)
        for pool in self.pools.values():pool.shutdown(wait=True)
        self.readers.shutdown(wait=True)

