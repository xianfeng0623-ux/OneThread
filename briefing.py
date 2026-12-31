"""Daily edition assembled from dated public excerpts, with source-bound review."""
import datetime as dt
import hashlib
import json
import re
import time
from collections import defaultdict
import writing
import continuity
import investigation_edit as ie
import daily_focus as focus
from live_sources import DOMESTIC,ABROAD

PUBLIC=set(DOMESTIC+ABROAD)-{'qq'}
def day(at=None):
    return dt.date.fromtimestamp(time.time() if at is None else at).isoformat()
def digest(v):
    return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True).encode()).hexdigest()[:24]

def stable(bv,n):
    # Same ID as core.js, including UTF-16 surrogate pairs.
    value='|'.join(n[k] for k in ('engine','name','url','claim')).encode('utf-16-le')
    h=0
    for i in range(0,len(value),2):h=(h*31+value[i]+256*value[i+1])&0xffffffff
    key=''
    while h:
        h,r=divmod(h,36);key='0123456789abcdefghijklmnopqrstuvwxyz'[r]+key
    return bv+'-'+n['engine']+'-'+(key or '0')

def clip(t,n):
    s=' '.join(str(t or '').split())
    s=re.sub(r'https?://\S+','[链接]',s)
    s=re.sub(r'(?i)(?:Bearer\s+|sk-|(?:api[_-]?key|cookie|access_token)\s*[:=]\s*)\S+','[已隐藏]',s)
    return s[:n]

def source_context(a):
    """Expand only within the exact passage of an already eligible public citation."""
    quote=clip(a['quote'],210)
    raw=clip(a.get('text',''),1200)
    pos=raw.find(quote)
    if pos<0 or not quote:return quote
    # Intake already caps a passage at 550 characters. Short quotes near its end can
    # otherwise lose the earlier experiment, including the control and the units.
    start=max(0,min(pos-220,len(raw)-550))
    part=raw[start:start+550]
    part=re.sub(r'(?i)[\w.%-]+@[\w.-]+|@[^\s，。：；]{1,32}|[a-z0-9_-]{36,}|\b\d{9,}\b|(?:password|token|密码|验证码|口令)\s*[:=：]\s*\S+', '[已隐藏]',part)
    return part if quote in part else quote

def library(videos,jobs,sites):
    """The server selects material. No user writing or private chat enters the pool."""
    out={}
    def add(key,at,topic,domain,origin,kind,statement,quotes,family=''):
        if not quotes or not at:return
        item=dict(key=key,day=day(at),topic=clip(topic,80),domain=clip(domain,32),origin=origin,
                  kind=clip(kind,50),claim=clip(statement,230),quotes=quotes)
        item['family']=family or ('domain:'+domain)
        item['stamp']=digest(item)
        out[key]=item
    if 'bilibili' in sites:
        for v in videos:
            for n in v['notes']:
                if not n['claim'] or n['claim'] not in n['body']:continue
                start=max(0,n['body'].find(n['claim'])-100)
                add(stable(v['bv'],n),v['at'],n['name'],n['domain'],v['bv'],n['kind']+' · 单条材料',
                    n['claim'],[dict(source='bilibili',title=clip(v['title'],88),kind=n['kind'],quote=clip(n['body'][start:],440))])
    for j in jobs:
        if not j.get('cfg',{}).get('ai'):continue
        allowed=PUBLIC.intersection(sites,j['cfg']['sites'])
        active={b['id'] for b in j['front'] if b['status'] not in ('ignored','review','archive') and
                (not b.get('ref') or b['ref'].get('source') in allowed)}
        for f in j['findings']:
            if f.get('raw') or f['route'] not in active or f.get('relevance') not in ('direct','adjacent'):continue
            refs=f.get('support',[])+f.get('against',[])
            if not f.get('support') or any(a.get('source') not in allowed for a in refs):continue
            quotes=[dict(source=a['source'],kind=clip(a.get('kind'),30),title=clip(a.get('title'),80),
                         side=side,quote=clip(a['quote'],210))
                    for side in ('support','against') for a in (f.get(side) or [])[:2] if a.get('quote')]
            origin=digest(f['support'][0].get('url') or f['support'][0].get('title') or f['id'])
            add('online'+f['id'],f['at'],f['name'],f['domain'],origin,'有分歧' if f.get('pending') else f['state'],f['statement'],quotes,'study:'+j['id'])
            if quotes and f.get('at'):
                row=out['online'+f['id']]
                passages=[a for side in ('support','against') for a in (f.get(side) or [])[:2] if a.get('quote')]
                expanded=[dict(q,quote=source_context(a)) for q,a in zip(quotes,passages)]
                if expanded!=quotes:row['contexts']=expanded
    return out

def shortlist(pool,when,preferred=()):
    buckets=defaultdict(list)
    for row in pool.values():
        if row['day']==when:buckets[row['family']].append(row)
    keys=sorted(buckets,key=lambda k:buckets[k][0]['domain'] not in preferred)
    rows=[]
    for i in range(80):
        for k in keys:
            if len(buckets[k])>i:rows.append(buckets[k][i])
        if len(rows)>=75:break
    return rows[:75]

def unpublished(pool,issues):
    # Restrict a new selection to sources not already shown in this user's archive.
    seen={k for issue in issues for story in issue['stories'] for k in story['refs']}
    origins={pool[k]['origin'] for k in seen if k in pool}
    return {k:r for k,r in pool.items() if k not in seen and r['origin'] not in origins}

def proposal(rows,call):
    origins={};families={}
    cards=[]
    for i,row in enumerate(rows,1):
        origin=origins.setdefault(row['origin'],len(origins)+1)
        cards.append(dict(id=i,origin=origin,series=families.setdefault(row['family'],len(families)+1),domain=row['domain'],topic=row['topic'],kind=row['kind'],
                          fact=row['claim'][:120],excerpt=' '.join(x['quote'] for x in row['quotes'])[:480]))
        if 'cluster' in row:cards[-1].update(cluster=row['cluster'],angle=row['angle'])
    targeted=bool(rows[0].get('cluster'))
    result=call('brief_plan',dict(day=rows[0]['day'],sources=cards))
    topics=[];used=set();series=set()
    for item in result.get('topics') or []:
        if not isinstance(item,dict) or not isinstance(item.get('refs'),list):continue
        query=writing.text(item.get('question'),100)
        refs=list(dict.fromkeys(n for n in item['refs'] if type(n)==int and 1<=n<=len(rows)))[:6]
        if not refs or not query or used.intersection(refs):continue
        if targeted:
            family=rows[refs[0]-1]['cluster']
            if family in series or any(rows[n-1]['cluster']!=family for n in refs):continue
        else:
            family=rows[refs[0]-1]['family']
            if len(families)>2 and family in series:continue
        used.update(refs);series.add(family)
        topics.append((query,writing.text(item.get('check'),180),[rows[n-1] for n in refs]))
        if len(topics)==(3 if targeted else 5):break
    return topics

def supported_numbers(text,rows):
    # Numeric details must appear in excerpts, not just the earlier AI summary.
    def numbers(s):
        s=re.sub(r'(?<=\d),(?=\d{3}(?!\d))','',s.replace('％','%'))
        return set(re.findall(r'\d+(?:\.\d+)?%?',s.replace(' %','%')))
    source=' '.join(q.get('quote','') for r in rows for q in r.get('quotes',[]))
    return numbers(text)<=numbers(source)

def checked(result,rows):
    if not isinstance(result,dict) or result.get('accept') is not True:return
    entry=writing.copy_item(dict(title=result.get('title'),text=result.get('intro')))
    blocks=result.get('paragraphs')
    if not entry or len(entry['title'])>30 or len(entry['text'])>125 or not isinstance(blocks,list) or not 2<=len(blocks)<=4:return
    parts=[];used={};seen={entry['text']}
    for block in blocks:
        if not isinstance(block,dict):return
        body=writing.text(block.get('text'),260)
        refs=block.get('refs')
        if len(body)<20 or body in seen or not isinstance(refs,list) or not refs:return
        if not all(type(n)==int and 1<=n<=len(rows) for n in refs):return
        if not supported_numbers(body,[rows[i-1] for i in refs]):return
        seen.add(body)
        keys=[]
        for n in dict.fromkeys(refs):
            row=rows[n-1];key=row['key']
            used[key]=row['stamp'];keys.append(key)
        parts.append(dict(text=body,refs=keys))
    if sum(len(p['text']) for p in parts)<(64 if rows[0].get('cluster') else 95):return
    if not supported_numbers(entry['title']+' '+entry['text'],[r for r in rows if r['key'] in used]):return
    return dict(**entry,paragraphs=parts,refs=used,origins=len({r['origin'] for r in rows if r['key'] in used}),
                domain=next(r['domain'] for r in rows if r['key'] in used),day=rows[0]['day'],key=digest([parts,used]))

def fact_pass(verified,verdict,rows):
    import citations
    marks=citations.match(verified,verdict,rows)
    if not marks:return
    # The reader must be able to check a number in the quotations actually displayed.
    visible=[dict(quotes=[a for group in mark.values() for a in group]) for mark in marks]
    if any(not supported_numbers(p['text'],[v]) for p,v in zip(verified['paragraphs'],visible)):return
    if not supported_numbers(verified['title']+' '+verified['text'],visible):return
    parts=[dict(p,anchors={k:group[0]['quote'] for k,group in by_card.items()})
           for p,by_card in zip(verified['paragraphs'],marks)]
    return dict(verified,paragraphs=parts,key=digest([verified['title'],verified['text'],parts,verified['refs']]),
                citations=marks,audited=True)

def evidence_note(story,rows):
    states={r.get('kind') for r in rows if r['key'] in story['refs']}
    if '有分歧' in states:return '来源说法有分歧'
    if states=={'有独立印证'}:return '有独立印证'
    if '部分印证' in states or '有独立印证' in states:return '部分说法待核实'
    return '尚待独立核实'

def assess(material,rows,call):
    material=dict(material,asOf=day(),inquiry=ie.inquiry(material['sources']))
    report=call('brief_check',material)
    verified=checked(report,rows)
    if not verified:
        if isinstance(report,dict) and report.get('accept') is True:return None,'有数字、引用或篇幅不合要求，逐项核对原话后缩小问题，不重复前稿。'
        return None,''
    problem=ie.problems(verified,rows)
    if problem:return None,problem
    final=call('brief_finish',dict(sources=material['sources'],draft=report,question=material['question'],asOf=day(),inquiry=material['inquiry']))
    approved=fact_pass(verified,final,rows)
    if approved:
        if not continuity.finish(approved,rows):return None,'必须用当期事实支撑主题。补充调查必须逐段核准原稿和补充资料，至少各用一条。'
        approved['question']=material['question']
        if rows[0].get('angle'):
            approved['angle']=rows[0]['angle']
            approved['evidenceNote']=evidence_note(approved,rows)
            approved['passages']={r['key']:digest(r['contexts']) for r in rows if r.get('contexts') and r['key'] in approved['refs']}
        return approved,''
    reason=writing.text(final.get('reason'),200) if isinstance(final,dict) else ''
    return None,reason or '逐段引用和原文没有逐一对应，请缩小判断并对齐每段的事实与出处。'

def repetition(story,include_intro=True):
    """Prioritize optional rewrites. Repeated subject names are not grounds for rejection."""
    seen=set();highest=0
    lead=[story['text']] if include_intro else []
    for text in lead+[p['text'] for p in story['paragraphs']]:
        line=re.sub(r'\W+','',text.casefold())
        pairs={line[n:n+2] for n in range(len(line)-1)}
        highest=max(highest,len(seen & pairs)/max(1,len(pairs)))
        seen.update(pairs)
    return highest

def article(topic,call,deferred=None,polish=None):
    question,check,rows=topic
    groups={}
    sources=[dict(id=i,day=r['day'],topic=r['topic'],state=r['kind'],origin=groups.setdefault(r['origin'],len(groups)+1),
                  statement=r['claim'],quotes=r['quotes']) for i,r in enumerate(rows,1)]
    for src,row in zip(sources,rows):
        if row.get('role'):src['role']=row['role']
    draft=call('brief_write',dict(question=question,check=check,sources=sources,inquiry=ie.inquiry(sources),asOf=day()))
    if not isinstance(draft,dict):return
    evidence=[{k:v for k,v in src.items() if k!='statement'} for src in sources]
    notes={k:writing.text(draft.get(k),100) for k in ('title','detail','contrast','limit','lens','test','dissent')}
    material=dict(question=question,sources=evidence,notes=notes,check=check)
    approved,reason=assess(material,rows,call)
    if deferred is not None and reason:
        deferred.append((dict(material,revision=reason),rows))
    if approved and polish is not None and repetition(approved)>(.21 if rows[0].get('cluster') else .25 if rows[0].get("role")=="原稿" else .32):
        polish.append((approved,material,rows))
    return approved

def tighten(story,rows,call):
    """Keep the question, replace repetition with a concrete example and recheck all citations."""
    evidence=[dict(id=i,day=r['day'],topic=r['topic'],state=r['kind'],quotes=r['quotes'],
                   origin=next(n for n,x in enumerate(rows,1) if x['origin']==r['origin'])) for i,r in enumerate(rows,1)]
    advice=('这篇稿子几次在说一个意思。只保留其中一个实际困惑。找一组原话里真实的对比、实验或例子，'
            '写清谁在什么场合做了什么、有什么不同。先用日常话写读者该注意的区别。'
            '标题是完整的陈述，导语用一句话直接告诉读者下一次要看哪里。正文第一段用具体的细节或同一口径的对照，'
            '第二段解释原因或怎样查证，不能重复第一段。两段合计尽量不超过150字。'
            '不要写“这篇文章说”“某计费文章”串联来源，可用“一位作者实测”等自然交代来源。'
            '说明外行不熟悉的词，给出明确动作，避免公式和参数罗列。个人实验必须限定条件，不能概括成普遍规律。'
            '优先抓住同一材料中的对比，缺证据的判断删掉。不得抄旧稿中的错误。')
    advice+=('重点检查标题与对照是否在讲同一个变量。先找事实最完整、两种情形只差一个条件的例子，'
             '允许在原题范围内把焦点换成这个实际例子，标题点出这个变化或具体场景。原稿只供查重，不必保留原稿的归因。'
             '例子里若改变的是甲，不能拿它证明乙。标题、导语、正文、建议必须全都围绕甲。'
             '只交代比较需要的信息，不罗列版本号或公式。用读者看得懂的动作代替术语。'
             '若资料还记录了省时、省钱或避免误判的具体做法，优先围绕那种做法写明做法与效果。'
             '没有直接支持的数字一律不写，不能把个案当普遍规律。标题避免“因、致、系”这类压缩句式。')
    advice+=('读者只需要一种能用的办法。若例子含有多组数据，优先只留读者最需要的一组对比结果。'
             '标题用自然的中文，写明对象和可借鉴的做法。导语只有一句，交代实际变化和结果，不能重复正文末尾的建议。'
             '第一段还原使用场合，第二段写作者具体改了哪一步、下次读者可以怎样试，说明这是个案。'
             '不要重复结论，不要罗列无助于判断的精确数字。')
    payload=dict(question=story['question'],sources=evidence,revision=advice,
                 previous=dict(title=story['title'],intro=story['text'],paragraphs=[p['text'] for p in story['paragraphs']]))
    revised,_=assess(payload,rows,call)
    return revised if revised and focus.readable(revised) else None

def edition(rows,call,progress=lambda s:None,history=None,reader=None):
    if not rows:raise ValueError('这一天没有可用的公开材料')
    if len({r['day'] for r in rows})!=1:raise ValueError('调查材料日期不一致')
    remaining=16
    def request(kind,data):
        nonlocal remaining
        if personalized and remaining<=1 and kind in ('brief_write','brief_check','brief_finish'):return None
        if remaining<=0:raise ValueError('本期编审额度已用完')
        remaining-=1
        try:return call(kind,data)
        except ValueError as exc:
            # A single malformed response must not discard the other reviewed articles.
            if not personalized or 'JSON' not in str(exc):raise
            if remaining>(0 if data.get('briefFit')=='review' else 1):
                remaining-=1
                try:return call(kind,dict(data,formatReminder='只给一个完整 JSON 对象。正文和引文内用中文引号，保留规定字段。'))
                except ValueError as retry:
                    if 'JSON' not in str(retry):raise
            if kind in ('brief_check','brief_write','brief_finish'):return None
            raise
    personalized=reader is not None
    if personalized:
        progress('筛选能帮助你做判断的材料')
        prior=focus.earlier(history[1]) if history else []
        rows=focus.select(rows,reader,prior,request)
        rows=[dict(r,quotes=r.get('contexts',r['quotes'])) for r in rows]
    topics=proposal(rows,request)
    if personalized and not topics:raise focus.NothingNew(focus.EMPTY)
    if history and not personalized:
        pool,issues=history
        index=continuity.Index(pool)
        topics=[continuity.with_history(t,index,issues) for t in topics]
    stories=[];deferred=[];polish=[]
    def add(story):
        if story and all(old['title']!=story['title'] for old in stories):stories.append(story)
    for i,topic in enumerate(topics,1):
        if personalized and remaining<4:break
        progress('撰写和核对第 '+str(i)+' 篇，共 '+str(len(topics))+' 篇')
        add(article(topic,request,deferred,polish))
    # Rework rejected articles at most once without increasing the per-issue cap.
    for material,source_rows in deferred:
        if remaining<2+int(personalized):break
        progress('按退稿意见重写，重新核对引文')
        story,_=assess(material,source_rows,request)
        add(story)
    for earlier,material,source_rows in sorted(polish,key=lambda x:-repetition(x[0])):
        if remaining<2+int(personalized):break
        if earlier not in stories:continue
        progress('压缩重复段落，重新核对引文')
        advice='初稿的几段反复在说同一件事。请用两段写透，每段讲一种不同的情形。选原话里另外一处有用细节作对照，不能为求新而加事实。第一段讲实际做法，第二段讲换个场合该怎么判断。保留是谁的说法，避免把活动当作现行承诺。'
        try:
            if personalized:improved=tighten(earlier,source_rows,request)
            else:improved,_=assess(dict(material,revision=advice),source_rows,request)
        except ValueError:
            break
        # A lead is allowed to summarize the opening. Prefer fresh facts in the body.
        if (improved and (repetition(improved,False)<repetition(earlier,False) or
                         personalized and repetition(improved)<repetition(earlier))
                and (personalized or improved['origins']>=earlier['origins'])
                and not any(s is not earlier and s['title']==improved['title'] for s in stories)):
            stories[stories.index(earlier)]=improved
    if personalized:
        progress('检查成稿是否切题，能否一遍读懂')
        stories=focus.review(stories,reader,prior,request)
        if not stories:raise focus.NothingNew(focus.EMPTY)
    if not stories:raise ValueError('本轮没有通过逐段引文核对的成稿，保留原简报和摘录')
    return dict(id=digest(stories),day=rows[0]['day'],at=int(time.time()),stories=stories,requests=16-remaining)

def introductions(rows,call):
    """Reuse the same review pipeline for standalone knowledge entries."""
    by={};cards=[]
    for n,r in enumerate(rows,1):
        cards.append(dict(id=n,key=r['key'],kind='记录',name=r['topic'],text=r['claim'],
                          status=r['kind'],quotes=r['quotes']))
        by[r['key']]=r
    plan=dict(groups=[dict(id=1,name='解释这个对象及其实际意义',sections={})],
              paths={k:[1,0] for k in by},types={k:'route' for k in by})
    def ask(role,**data):
        return call('mind_'+role,dict(question='给第一次了解该事物的人写一段独立、具体、能看懂的介绍。',**data))
    writing.edit_plan(plan,dict(cards=cards),ask,standalone=True)
    return {k:dict(title=v['headline'],text=v['answer'],stamp=by[k]['stamp']) for k,v in plan['copy'].items()}

STORE='editorial-v1'
def empty():
    return dict(issues=[],profiles={},revision='')

def publish(state,issue):
    state['issues']=[issue]+[x for x in state['issues'] if x['id']!=issue['id']][:13]
    keep={s['key'] for i in state['issues'] for s in i['stories']}
    for bucket in ('followups','reviewed'):
        if bucket in state:state[bucket]={k:v for k,v in state[bucket].items() if k in keep}
    if 'citations' in state:
        keep.update(v['key'] for batch in state.get('followups',{}).values() for v in batch)
        state['citations']={k:v for k,v in state['citations'].items() if k in keep}
    state['revision']=str(time.time_ns())

def attach(state,parent,story,stamp):
    key=parent['key']
    previous=state.get('followups',{}).get(key,[])
    if story:
        if story.get('parent')!=key or not story.get('audited') or not parent['refs'].keys()&story['refs'].keys() or not story['refs'].keys()-parent['refs'].keys():
            raise ValueError('补充调查缺少原稿或补充资料')
        if any(v['key']==story['key'] for v in previous):raise ValueError('这份补充调查已保存')
        state['followups']={**state.get('followups',{}),key:[story]+previous}
    state['reviewed']={**state.get('reviewed',{}),key:stamp}
    state['revision']=str(time.time_ns())

def current(story,pool):
    return (bool(story['refs']) and all(pool.get(k,{}).get('stamp')==v for k,v in story['refs'].items())
            and all(digest(pool.get(k,{}).get('contexts'))==v for k,v in story.get('passages',{}).items()))

class Desk:
    """Run at most one editorial assignment; publish only a verified complete result."""
    def __init__(self,app,video_source):
        import threading
        self.app=app;self.e=app.engine;self.read=video_source or (lambda:[])
        self.worker=None;self.stop_event=threading.Event()
        self.allowed=False;self.auto=False;self.profile_auto=False
        self.busy=False;self.status='';self.due=0;self.retry=0;self.epoch=0;self.preferred=[]
        self.hidden=set();self.signature=None;self.last_skip=None
        with self.e.con() as c:
            row=c.execute('select v from settings where k=?',(STORE,)).fetchone()
        self.data=json.loads(row[0]) if row else empty()
        if video_source:
            self.worker=threading.Thread(target=self.loop,name='daily-edition',daemon=True)
            self.worker.start()
    def update(self,d):
        allowed=d.get('semantic') is True and not d.get('block')
        auto=allowed and d.get('autoBrief') is True
        profiles=allowed and d.get('autoIntro') is True
        if (allowed,auto,profiles)!=(self.allowed,self.auto,self.profile_auto):
            self.epoch+=1;self.due=0;self.retry=0
        self.allowed,self.auto,self.profile_auto=allowed,auto,profiles
        preferred=self.preferred
        hidden=self.hidden
        if isinstance(d.get('preferredDomains'),list):
            preferred=[s for s in d['preferredDomains'][:15] if isinstance(s,str) and len(s)<50]
        if isinstance(d.get('hiddenBriefIds'),list):
            hidden={k for k in d['hiddenBriefIds'][:4000] if isinstance(k,str) and len(k)<=220}
        stamp=(self.e.signature,tuple(preferred),frozenset(hidden),tuple(self.e.prefs.get('sites',())))
        if stamp!=self.signature:
            self.preferred,self.hidden=preferred,hidden
            self.signature=stamp
            self.epoch+=1;self.retry=self.due=0;self.last_skip=None
    def state(self,known):
        d=dict(id=self.data['revision'],status=self.status,busy=self.busy,focused=True)
        if known!=d['id']:d.update(issues=self.data['issues'],profiles=self.data['profiles'],followups=self.data.get('followups',{}),citations=self.data.get('citations',{}))
        return d
    def sources(self):
        records=self.read()
        with self.e.lock:
            return library(records,self.e.jobs.values(),self.e.prefs.get('sites',['bilibili']))
    def store(self,state):
        state['revision']=str(time.time_ns())
        with self.e.con() as c:
            c.execute('insert or replace into settings values(?,?)',(STORE,json.dumps(state,ensure_ascii=False)))
        self.data=state
    def assign(self,mode='auto',key=''):
        import threading
        auto=mode=='auto'
        if self.busy:
            if auto:return
            raise ValueError('正在写稿，请等待审稿完成')
        if not self.allowed or not self.app.alive():
            if auto:return
            raise ValueError('请恢复后台并允许研究及语义整理')
        if auto and (not (self.auto or self.profile_auto) or time.time()<max(self.retry,self.due)):return
        self.busy=True
        if not auto:self.status='正在查看公开材料'
        self.task=threading.Thread(target=self.run,args=(self.epoch,mode,key),name='editorial-job',daemon=True)
        self.task.start()
    def run(self,epoch,mode,key):
        import model_bridge as model
        def valid():
            return epoch==self.epoch and self.allowed and self.app.alive() and not self.stop_event.is_set()
        def progress(msg):
            with self.e.lock:self.status=msg
        def call(role,data):
            with self.e.models,model.charging('background'):
                if not valid():raise ValueError('权限发生变化，未发布')
                out=self.e.team.call(role,data,limit,scope='editorial',valid=valid,allow=False,share=False)
            if 'error' in out:raise ValueError(out['error'])
            return out['value']
        try:
            self.due=time.time()+300
            if not valid():return
            pool=self.sources()
            limit=self.e.prefs.get('limit',500)
            if mode=='brief' and isinstance(key,str) and key.startswith('follow:'):
                target=key[7:]
                parent=next((s for i in self.data['issues'] for s in i['stories'] if s['key']==target),None)
                past=self.data.get('followups',{}).get(target,[])
                rows,stamp=continuity.context(parent,pool,past)
                if not any(r['role']=='补充' for r in rows) or self.data.get('reviewed',{}).get(target)==stamp:
                    progress('没有新的相关摘录，未调用模型。')
                    return
                if model.budget(limit)['shared']<6:raise ValueError('共享额度不足，保留原稿')
                story,n=continuity.supplement(parent,rows,call,progress)
                fresh=self.sources()
                with self.e.lock:
                    if not valid():return
                    if any(fresh.get(r['key'],{}).get('stamp')!=r['stamp'] for r in rows):
                        raise ValueError('资料已变化，未发布补充调查')
                    state=dict(self.data)
                    attach(state,parent,story,stamp)
                    self.store(state)
                    self.status=('已发布补充调查《'+story['title']+'》' if story else '没有通过核对的新结论，保留原稿')+' · 使用 '+str(n)+' 次'
                return
            auto=mode=='auto'
            when=day()
            prior=self.data['issues']+[{'stories':v} for v in self.data.get('followups',{}).values()]
            with self.e.lock:
                reader=focus.profile(self.e.interest,self.e.jobs.values(),self.preferred)
                visible={k:r for k,r in pool.items() if k not in self.hidden}
            if mode=='brief' and not any(r['day']==when for r in visible.values()):
                when=max((r['day'] for r in visible.values()),default=when)
            candidates=unpublished(visible,prior) if mode=='brief' and key=='unpublished' else visible
            rows=[r for r in candidates.values() if r['day']==when]
            if mode=='brief' and key=='unpublished' and not rows:
                progress('这一天的来源都已经用过，未调用模型。')
                return
            done=any(issue['day']==when for issue in self.data['issues'])
            stamp=digest([when,sorted(r['stamp'] for r in rows),reader])
            brief=mode=='brief' or (auto and self.auto and rows and not done and self.last_skip!=stamp and focus.available(reader))
            if not brief:
                if auto and not self.profile_auto:return
                rows=[r for k,r in visible.items() if (auto and r['day']==when or k==key)
                      and self.data['profiles'].get(k,{}).get('stamp')!=r['stamp']][:8]
                if not rows:
                    if not auto:progress('没有新的公开材料可供写作')
                    return
            if model.budget(limit)['shared']<(min(16,3+5*len(rows)) if brief else 2):
                raise ValueError('共享额度不足，保留现有内容')
            if brief:
                progress('正在比较材料、选定调查题目')
                rows=focus.shortlist(rows,reader,self.e.root)
                try:
                    result=edition(rows,call,progress,(visible,prior),reader=reader)
                except focus.NothingNew:
                    if auto:self.last_skip=stamp
                    raise
            else:
                progress('正在撰写和复核知识介绍')
                result=introductions(rows,call)
            fresh=self.sources()
            with self.e.lock:
                if not valid():return
                state=dict(self.data)
                if brief:
                    if reader['interests']!=self.e.interest.strip():raise ValueError('偏好已更新，保留原稿')
                    if not all(current(s,fresh) for s in result['stories']):raise ValueError('来源已变化，保留原稿')
                    publish(state,result)
                else:
                    if not all(fresh.get(k,{}).get('stamp')==v['stamp'] for k,v in result.items()):
                        raise ValueError('资料已变化，未替换介绍')
                    state['profiles']={k:v for k,v in {**state['profiles'],**result}.items() if k in fresh}
                self.store(state)
                self.status='已发布 '+str(len(result['stories']))+' 篇调查简报' if brief else '已更新 '+str(len(result))+' 条介绍'
        except Exception as err:
            self.retry=time.time()+3600
            progress(str(err)[:78] if isinstance(err,ValueError) else '撰写未完成，原有资料已保留')
        finally:
            with self.e.lock:self.busy=False
    def loop(self):
        while not self.stop_event.wait(30):
            with self.e.lock:self.assign()
    def close(self):
        self.stop_event.set()
        if self.worker:self.worker.join(timeout=2)
        if getattr(self,'task',None):self.task.join(timeout=3)

