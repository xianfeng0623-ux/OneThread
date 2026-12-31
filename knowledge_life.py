"""Fact freshness and evidence changes are independent of job and verification status."""
import copy
import time


def now():return int(time.time())
def fp(*values):
    from verification import fp as fingerprint
    return fingerprint(*values)


PERIODS={'原理':0,'一般资料':0,'价格与权益':30,'产品与服务':90,'限时活动':7}
AUDIT_RULE="""
每项 reviews 可附 timing 对象。category 从原理、一般资料、价格与权益、产品与服务、限时活动中选，判断依据为本条判断的性质，不按产品名称分类。
如引用原话有明确适用条件，把连续原文片段放入 condition。不清楚就留空。不要猜测生效、失效或个人额度重置时间。
"""


def timing(review,refs):
    raw=review.get('timing')
    if not isinstance(raw,dict):return {}
    category=raw.get('category')
    if not isinstance(category,str) or category not in PERIODS:return {}
    condition=raw.get('condition')
    if not isinstance(condition,str) or not 2<=len(condition)<=160 or not any(condition in r.get('quote','') for r in refs):
        condition=''
    return dict(category=category,condition=condition)


def version(f):
    return copy.deepcopy({k:v for k,v in f.items() if k not in ('versions','pending','life')})


def stamp(f):
    def sources(key):
        return sorted(fp(v.get('id'),v.get('key'),v.get('quote'),v.get('source'),v.get('at')) for v in f.get(key,[]))
    return fp(bool(f.get('raw')),f.get('statement'),f.get('state'),sources('support'),sources('against'),sorted(f.get('full_support',[])))


def state(f):
    return fp(stamp(f),stamp(f.get('pending') or {}),f.get('life',{}))


def notice_key(f):
    # Checking the same references or scheduling another attempt does not change the finding.
    details={k:v for k,v in f.get('life',{}).items() if k not in ('checked','scheduled')}
    return fp(stamp(f),stamp(f.get('pending') or {}),details)


def init(f):
    life=f.setdefault('life',{})
    life.setdefault('first',f.get('at',0))
    life.setdefault('checked',f.get('at',0) if not f.get('raw') else 0)
    advice=f.get('timing') or {}
    life.setdefault('category',advice.get('category','一般资料'))
    if advice.get('condition'):life.setdefault('condition',advice['condition'])
    days=PERIODS.get(life['category'],0)
    if days and life.get('checked'):life.setdefault('reviewAt',life['checked']+days*86400)
    return life


def due(f,clock=None):
    life=f.get('life') or {}
    clock=now() if clock is None else clock
    return bool(life.get('status')=='待复查' or
                any(0<t<=clock for t in (life.get('reviewAt',0),life.get('expires',0))))


def revise(j,f,before,reason,actor,*,candidate=None,origin=None):
    life=init(f)
    when=now()
    history=j.setdefault('factJournal',{}).setdefault(f['id'],[])
    history.append(dict(at=when,actor=actor,reason=reason,before=before,
                        after=version(f),candidate=version(candidate) if candidate else None,
                        route=origin or f.get('route'),details=copy.deepcopy(life)))
    life.update(changed=when,by=actor,reason=reason,revision=len(history))


def absorb(j,old,new,origin):
    # Never let fallback excerpts replace reviewed evidence.
    if new.get('raw') and not old.get('raw'):return ''
    new['route']=old['route']
    life=init(old)
    before=version(old)
    if stamp(new)==stamp(old):
        # A second audit can cite the same stored excerpt without retrieving it again.
        return ''
    disputed=bool(new.get('against') or new.get('state')=='存在分歧')
    # A person's decision or a previous conflict may not be silently discarded.
    if disputed or old.get('pending') or old.get('against') or life.get('decision'):
        if stamp(new)==stamp(old.get('pending') or {}) or life.get('rejected')==stamp(new):return ''
        old['pending']=version(new)
        reason='反例有变化，待确认' if disputed else '依据已变化，待复核'
        revise(j,old,before,reason,'分析员',candidate=new,origin=origin)
        return reason
    protected={k:old[k] for k in ('relevance','returns','sense','life') if k in old}
    versions=[before]+old.get('versions',[])[:1]
    old.update(new,**protected,versions=versions)
    if not new.get('raw'):old.pop('raw',None)
    if not due(old):life['checked']=new.get('at') or now()
    if not life.get('manual'):
        life.pop('condition',None)
        if new.get('timing',{}).get('category') in PERIODS:
            life['category']=new['timing']['category']
    reason='支持材料或印证情况有变化'
    revise(j,old,before,reason,'分析员',origin=origin)
    return reason


def decide(j,f,d):
    if d.get('expected') is not None and d['expected']!=state(f):
        raise ValueError('依据或复核记录已变更，请重新打开档案核对')
    op=d.get('choice')
    before=version(f)
    pending=f.get('pending')
    versions=list(f.get('versions',[]))
    if op in ('keep','accept') and not pending:raise ValueError('当前没有待决定的版本')
    if op=='schedule':
        category=d.get('category')
        if not isinstance(category,str) or category not in PERIODS:raise ValueError('请选择资料类型')
        fields={k:d.get(k,0) for k in ('reviewAt','expires','starts')}
        if any(type(v)!=int or not 0<=v<=32503680000 for v in fields.values()):raise ValueError('请核对时间')
        if fields['expires'] and fields['expires']<=fields['starts']:raise ValueError('失效时间必须晚于生效时间')
        life=init(f)
        life.update(fields,category=category,manual=True)
        life.pop('scheduled',None)
        reason='调整适用期与复查安排'
    elif op in ('keep','accept','0','1'):
        if op in ('0','1') and int(op)>=len(versions):raise ValueError('版本不存在')
        life=init(f)
        if op=='keep':
            reason='保留原判断'
            life['rejected']=stamp(pending)
            f.pop('pending')
        else:
            new=pending if op=='accept' else versions.pop(int(op))
            reason='采用新版' if op=='accept' else '恢复历史判断'
            retained={k:f[k] for k in ('id','route','relevance','returns','sense') if k in f}
            f.clear()
            f.update(version(new))
            f.update(retained,life=life,versions=[before]+versions[:1])
            life.pop('rejected',None)
            life.pop('condition',None)
            if not life.get('manual'):
                for k in ('reviewAt','category'):life.pop(k,None)
            life['checked']=f.get('at',0)
            life.pop('status',None)
        life.update(decision=op,decidedAt=now())
    else:raise ValueError('无效的复核选择')
    revise(j,f,before,reason,'用户',candidate=pending)
    return reason


def history(j,f):
    from collaboration import PUBLIC
    allowed=set(j['cfg']['sites']) & PUBLIC
    result=[]
    for row in j.get('factJournal',{}).get(f['id'],[]):
        if any(ref.get('source') not in allowed for k in ('before','after','candidate') for side in ('support','against')
               for ref in (row.get(k) or {}).get(side,[])):
            result.append(dict(at=row['at'],reason='来源授权已调整，隐藏历史材料',actor=row['actor']))
        else:result.append(row)
    return copy.deepcopy(result[::-1])


def finish_review(j,branch,candidate,samples,failed=False):
    """Close an existing tracking attempt without ever advancing the job or the budget."""
    target=branch.pop('reviewFinding',None)
    f=next((v for v in j['findings'] if v['id']==target),None)
    if not f:return
    life=init(f)
    clock=now()
    scheduled=life.get('scheduled',0)
    if not scheduled or not due(f,clock):return
    acquired={v['id']:v for v in samples if v.get('acquired') and scheduled<=v['acquired']<=clock
              and v.get('kind') not in ('snippet','answer_summary','网页摘要','网页标题')}
    def current(ref):
        v=acquired.get(ref.get('id'))
        return (v and v.get('source') in j['cfg']['sites'] and v.get('key')==ref.get('key')
                and ref.get('quote') and ref['quote'] in v.get('text',''))
    before=version(f)
    if f.get('pending') or f.get('against'):
        reason='复查发现分歧，等待确认'
    elif failed:
        reason='来源读取未完成，保留待复查'
    elif not candidate or stamp(candidate)!=stamp(f) or not any(
            current(r) and r.get('id') in candidate.get('full_support',[]) for r in candidate.get('support',[])):
        reason='本轮缺少新取得且能完整支持原判断的材料，保留待复查'
    else:
        for ref in f['support']:
            if current(ref):ref['acquired']=acquired[ref['id']]['acquired']
        life['checked']=clock
        if 0<life.get('expires',0)<=clock:
            reason='取得支持材料，但已过适用期，需核实新的有效期'
        else:
            days=PERIODS.get(life['category'],0)
            life['reviewAt']=clock+days*86400 if days and not life.get('manual') else 0
            life.pop('status',None)
            reason='本轮取得支持材料，完成复查'
    revise(j,f,before,reason,'分析员',origin=branch['id'])


def select(j,branches):
    # Only choose among the already eligible branches of an existing tracking pass.
    # No separate background job, no new quota or auto-resume.
    candidates={b['id']:b for b in branches if not b.get('userHold')}
    stale=[f for f in j['findings'] if f.get('route') in candidates and not f.get('raw')
           and not f.get('pending') and due(f) and f.get('relevance')=='direct'
           and now()-f.get('life',{}).get('scheduled',0)>=86400]
    if not stale:return None
    f=min(stale,key=lambda v:v['life'].get('scheduled',0))
    return candidates[f['route']],f
