"""Per-research stop conditions and private ranking. Never put exclusion terms into search strings."""
import re,time
import model_bridge as model
from verification import independent,canonical
MODES=('normal','fill','alternative','world')
def scope(j):return j['id']+'/'+str(j.get('goalId') or 'initial')
def sources(j):
    distinct=[]
    for fact in j.get('findings',[]):
        if fact.get('raw') or fact.get('state')!='有独立印证':continue
        full=set(fact.get('full_support',[]))
        for a in fact.get('support',[]):
            if a.get('id') not in full or not all(a.get(k) for k in ('text','source','quote','title','url','thread')):continue
            if all(independent(a,b) for b in distinct):distinct.append(a)
    return {str(a['source'])+'/'+str(a['thread']) for a in distinct}
def configure(j,req):
    mode=req.get('mode','normal')
    if mode not in MODES:raise ValueError('请选择探索方向')
    keywords=req.get('exclude',[])
    if not isinstance(keywords,list) or len(keywords)>16 or any(not isinstance(k,str) or not 1<=len(k)<=42 for k in keywords):raise ValueError('最多设置 16 条本机排除词')
    p=dict(mode=mode,exclude=keywords,since=int(time.time()),baseline=sorted(sources(j)),start=model.per_study(scope(j)),idle=0)
    for key,limit in [('sources',5000),('quiet',2000),('calls',100000),('until',4200000000)]:
        v=req.get(key,0)
        if type(v)!=int or not 0<=v<=limit:raise ValueError('停止条件须为范围内的整数')
        if key=='until' and v and v<=time.time():raise ValueError('截止时间应晚于当前时间')
        p[key]=v
    j['studyPolicy']=p
    if j.pop('stopReason',None):j['hint']='已调整条件，等待你继续课题'
def progress(j,detail=False):
    p=j.get('studyPolicy',{})
    calls=model.per_study(scope(j)) if detail or p.get('calls') else 0
    added=len(sources(j)-set(p.get('baseline',[]))) if p.get('sources') else 0
    return dict(**{k:v for k,v in p.items() if k!='baseline'},used=max(0,calls-p.get('start',0)),total=calls,added=added)
def cause(j):
    p=j.get('studyPolicy')
    if not p:return ''
    if p['until'] and time.time()>=p['until']:return '到达截止时间'
    if p['quiet'] and p['idle']>=p['quiet']:return '连续 '+str(p['idle'])+' 轮没有新增判断'
    if p['calls'] or p['sources']:
        v=progress(j)
        if p['calls'] and v['used']>=p['calls']:return '达到单题探索次数上限'
        if p['sources'] and v['added']>=p['sources']:return '新增独立出处已达目标'
    return ''
def enforce(e,j):
    reason=cause(j)
    if not reason:return False
    if j.get('status')!='paused':
        j.update(status='paused',hint='自动暂停 · '+reason,stopReason=reason)
        e.log(j,j['hint']);e.save(j)
    return True
def bias(j,b):
    p=j.get('studyPolicy') or {}
    if not p or not b.get('ref') or b.get('manual'):return 0
    rating=b.get('rating') or {}
    mode=p.get('mode')
    if mode=='fill':return 25 if b.get('scope')=='map' and b.get('relation')=='direct' and rating.get('confidence',0)<80 else 0
    if mode=='world':return 25 if b.get('scope')=='world' else 0
    if mode=='alternative':return 25 if rating.get('features',{}).get('novelty') not in ('repeat','instance') and (rating.get('probe',0)>=3 or rating.get('bonus')) else 0
    return 0
def check_pending(j):
    p=j.get('studyPolicy') or {}
    updated=False
    terms=set()
    for x in p.get('exclude',[]):
        if canonical(x):terms.add(canonical(x))
        negative=re.fullmatch(r'(?:没有|无|不具备|不符合|非)(.{2,18}?)(?:身份|资格|条件|资质)?',x.strip())
        if negative and len(canonical(negative[1]))>=2:terms.add(canonical(negative[1]))
    for b in j['front']:
        if not b.get('ref') or b.get('manual') or b.get('rnd') or b.get('bridge'):continue
        if b['status'] not in ('ready','pending') and not b.get('heldByPolicy'):continue
        phrase=b.get('label','')
        was=(b.get('status'),b.get('hint'),phrase)
        quote=b['ref'].get('quote','')
        blocked=any(k in canonical(phrase+' '+quote) for k in terms)
        fragment=((b.get('rating') or {}).get('features') or {}).get('role')=='fragment' and not b.get('repairedFrom') or re.match(r'^(?:的|以及|and\s|of\s)',phrase,re.I)
        if fragment and not blocked and b['status']=='pending':continue
        if fragment and not blocked:
            # Repair only contiguous, unambiguous proper names in the public quote.
            candidates=set(re.findall(r'([A-Za-z][A-Za-z0-9._-]{2,25})\s*'+re.escape(phrase),quote))
            if not candidates and phrase.startswith('的'):
                candidates=set(re.findall(r'(?:^|[，。！？：、\s“（]|来自|使用|选择|接入|提到)([\u4e00-\u9fff]{2,8})'+re.escape(phrase),quote))
            if len(candidates)==1 and next(iter(candidates)) not in ('一个','我们','这个','他们','很多','所有','很多人','大家'):
                b['repairedFrom']=phrase
                b['label']=b['q']=candidates.pop();fragment=False
        if blocked or fragment:
            if not b.get('heldByPolicy'):b['heldByPolicy']=[b['status'],b.get('hint',''),b.get('scope','map')]
            b.update(status='archive',decision='watch',hint='对象不完整，待辨析' if fragment else '与本机排除条件冲突，已暂存')
        elif b.get('heldByPolicy'):
            b['status'],b['hint'],b['scope']=b.pop('heldByPolicy')
            b['decision']='preview' if b['stage']=='preview' else 'deepen'
        updated|=was!=(b.get('status'),b.get('hint'),b.get('label',''))
    return updated
def gap_key(text):
    # Only deduplicate explicit requests for identical artifacts within a planning cycle.
    if not re.search('官方|原始|一手|原文|官网',text):return ''
    t=re.sub(r'请|核查|核实|确认|寻找|查找|获取|提供|补齐|补充|查询|找到|查阅|检索|需要|官方|官网|一手|原始|原文|的|文档|页面|链接','',text)
    t=canonical(t.replace('价格表','定价').replace('价格','定价'))
    return t if len(t)>=4 else ''

