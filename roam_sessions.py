"""Scheduling and durable checkpoints for independent public discovery sessions.

All state changes run under the owning investigator's lock. Network I/O never does.
"""
from uuid import uuid4

from verification import now
import public_forums as forums

SITES={'hn':('hackernews','Hacker News'),'v2':('v2ex','V2EX'),'bili':('bilibili','B 站'),
       **{site:(site,label) for site,label in forums.LABEL.items()}}
FOLLOW_LABEL={'hn':'同一投稿人','v2':'同一板块','bili':'相关推荐',**forums.FOLLOW}
MAX_PARALLEL=3
ANGLES={
    'interest':'沿长期兴趣找能改变已有做法、修正旧判断的新材料',
    'near':'关注相邻领域，指出哪种方法可以迁移、仍缺哪项证据',
    'unknown':'跨出已知领域，优先陌生现象和新机制，即使暂时看不出用途',
}
WEIGHTS=dict(interest=4,near=3,unknown=3)


def options(cfg,d):
    count=d.get('roamParallel',cfg.get('roamParallel',1))
    if type(count)!=int or not 1<=count<=MAX_PARALLEL:
        raise ValueError(f'巡游同时运行的来源数应在 1 至 {MAX_PARALLEL} 之间')
    weights=d.get('weights',cfg.get('weights',WEIGHTS))
    if (not isinstance(weights,dict) or set(weights)!=set(ANGLES)
            or not all(type(v)==int and 0<=v<=100 for v in weights.values()) or not sum(weights.values())):
        raise ValueError('三种巡游方向的权重应为 0 至 100 的整数，至少一项大于零')
    cfg.update(roamParallel=count,weights=dict(weights))


def angle(state,cfg):
    # Smooth weighted round robin across sources. One slot per screening, never per handoff.
    weights=cfg['weights']
    parts=state.get('parts',{})
    if state.get('weights')!=weights:
        state['weights']=dict(weights)
        parts={}
    state['parts']=parts
    for k in ANGLES:parts[k]=parts.get(k,0)+weights[k]
    k=max((k for k in ANGLES if weights[k]),key=parts.get)
    parts[k]-=sum(weights.values())
    return k


def new(source):
    return dict(source=source,session='roam:'+uuid4().hex,revision=0,status='idle',
                history=[],started=0,last=0,detail='等待首次巡游',rounds=0,found=0)


def note(s,status,message,**more):
    s.update(status=status,detail=message,last=now())
    s['history']=(s['history']+[dict(at=s['last'],message=message,**more)])[-16:]


def recover(state):
    changed=False
    for s in state.setdefault('workers',{}).values():
        if s['status'] in ('reading','screening'):
            billed=s['status']=='screening'
            note(s,'paused' if billed else 'idle',
                 '上次筛选中断，可能已计费，待手动继续' if billed else '上次读取中断，等待下一轮')
            s['revision']+=1
            changed=True
    return changed


def control(state,cfg,d):
    key=d.get('source')
    if not isinstance(key,str) or key not in cfg['sources']:
        raise ValueError('请先选择巡游来源')
    workers=state['workers']
    s=workers[key]
    if d.get('session')!=s['session'] or s['revision']!=d.get('revision'):
        raise ValueError('巡游会话已经改变，请重新打开')
    op=d.get('operation')
    if op=='new' and s['status']=='ended':
        workers[key]=new(key)
        note(workers[key],'idle','已新建巡游会话')
        return
    if op=='pause' and s['status'] not in ('ended','paused'):
        note(s,'paused','已单独暂停，保留进度')
    elif op=='resume' and s['status']=='paused':
        note(s,'idle','已恢复，等待可用时段')
    elif op=='end' and s['status']!='ended':
        note(s,'ended','会话已结束，保留发现记录')
    else:
        raise ValueError('该操作已不适用，请重新打开')
    s['revision']+=1


def configure(state,cfg):
    workers=state['workers']
    for key in cfg['sources']:
        if key not in workers:workers[key]=new(key)
    for key,s in workers.items():
        if key not in cfg['sources'] and s['status'] not in ('ended','paused'):
            note(s,'paused','已移除来源，重新选择后需手动继续')
            s['revision']+=1


def queue(state,key):
    if key=='bili':return state['related']
    return state.setdefault('followups',{}).setdefault(key,[])


def claim(state,cfg,occupied,left):
    sources=cfg['sources']
    capacity=min(cfg['roamParallel']-len(occupied),left-len(occupied))
    batch=[]
    if capacity<=0:return batch
    for _ in range(len(sources)):
        key=sources[state['cursor']%len(sources)]
        state['cursor']+=1
        s=state['workers'][key]
        if key in occupied or s['status'] in ('ended','paused'):continue
        pending=queue(state,key)
        bv=pending[0] if pending else ''
        parent=state.get('parents',{}).get(bv,{}).copy()
        s.update(started=now(),rounds=s['rounds']+1,revision=s['revision']+1)
        s.pop('angle',None)
        note(s,'reading','正在读取'+FOLLOW_LABEL[key] if bv else '正在读取公开推荐')
        batch.append((key,s['session'],s['revision'],bv,parent))
        if len(batch)>=capacity:break
    if batch:
        state.update(after=now()+60*cfg['interval'],message='正在读取公开推荐')
    return batch
