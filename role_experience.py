"""User-approved, revocable references to a worker's distilled experience.

The source notebook is authoritative. Never replicate it into a global store.
Only the content explicitly displayed for review may enter another task's context.
"""
import uuid

from agent_models import TEAM_FOR
from verification import fp,now
from memory_bridge import safe


def stamp(job,role,row):
    return fp(job['id'],job.get('goalId'),role,row['id'],row.get('at'),
              row['focus'],row['note'],row.get('session'),row.get('sources'))


def target_key(job):
    return fp(job['id'],job.get('studyInstance'),job.get('goalId'),job['topic'])


def destinations(engine,source):
    from research_space import allowed
    return [dict(id=j['id'],topic=j['topic'],stamp=target_key(j),sites=sorted(allowed(engine,j)))
            for j in engine.jobs.values() if j is not source and j['cfg'].get('ai') and allowed(engine,j)]


def permitted_target(engine,share,sites):
    from research_space import allowed
    if not share.get('target'):return True
    current=engine.jobs.get(share['target'])
    return bool(current and current['cfg'].get('ai') and target_key(current)==share.get('targetKey')
                and set(sites)<=allowed(engine,current))


def projected(row):
    # Authorizations, consent identifiers and scope metadata are for the local controller only.
    return {k:row[k] for k in ('focus','note','at') if k in row}


def eligible(engine,job,role,row):
    from collaboration import WORKERS,brief
    from research_space import allowed
    if (not job or not job['cfg'].get('ai') or job.get('private') or job['cfg'].get('group')
        or role not in WORKERS or not TEAM_FOR.get(role) or not row.get('experience')
        or not row.get('session') or not row.get('sources') or not row.get('id')):
        return False
    return (set(row['sources'])<=allowed(engine,job) and
            all(safe(row.get(k)) and brief(row[k],260)==row[k] for k in ('focus','note')))


def describe(engine,job,role,row):
    share=row.get('reuse') or {}
    if not share and not row.get('experience'):return
    row['canReuse']=eligible(engine,job,role,row)
    if row['canReuse'] or share:
        row['revision']=stamp(job,role,row)
        row['reusable']=bool(share and row['canReuse'] and share.get('revision')==row['revision']
                             and permitted_target(engine,share,row.get('sources',[])))


def change(engine,job,board,role,data):
    row=next((r for r in board['roles'].get(role,{}).get('memory',[]) if r.get('id')==data.get('entry')),None)
    if not job or not row or type(data.get('enable'))!=bool:raise ValueError('未找到可授权的工作经验')
    revision=stamp(job,role,row)
    token=(row.get('reuse') or {}).get('token','')
    if revision!=data.get('revision') or token!=data.get('token',''):
        raise ValueError('经验或授权已变化，请刷新后核对')
    if data['enable']:
        if token or not eligible(engine,job,role,row):raise ValueError('当前记录不可跨课题复用')
        share=dict(token=uuid.uuid4().hex,revision=revision,at=now())
        target=data.get('target','')
        if not isinstance(target,str) or target==job['id']:raise ValueError('请选择其他课题')
        if target:
            share.update(target=target,targetKey=data.get('targetKey'))
            if not permitted_target(engine,share,row['sources']):raise ValueError('接收课题的目标或授权范围已变，请重新核对')
        row['reuse']=share
    else:
        row.pop('reuse',None)


def pool(engine,target,role):
    from collaboration import WORKERS
    from research_space import allowed
    if not target or role not in WORKERS or not target['cfg'].get('ai') or not engine.team.policy['enabled']:return []
    sites=allowed(engine,target)
    if not sites:return []
    rows=[]
    for job in engine.jobs.values():
        if job is target:continue
        for source,book in job.get('team',{}).get('roles',{}).items():
            if TEAM_FOR.get(source)!=TEAM_FOR.get(role):continue
            for item in book.get('memory',[]):
                share=item.get('reuse')
                if share and share.get('target') and (share['target']!=target['id'] or share.get('targetKey')!=target_key(target)):
                    continue
                if (not share or not eligible(engine,job,source,item) or not set(item['sources'])<=sites or
                    share.get('revision')!=stamp(job,source,item)):continue
                rows.append(dict(job=job['id'],role=source,entry=item['id'],token=share['token'],
                                 at=item['at'],focus=item['focus'],note=item['note']))
    return rows


def choose(focus,candidates):
    """Run outside engine locks. No scope identifiers or credentials go into the index."""
    if not focus or not candidates:return []
    import memory_bridge
    hits=memory_bridge.recall(focus,[r['focus']+' '+r['note'] for r in candidates])
    if hits is None:
        import live_sources
        words=live_sources.words(focus)
        hits=sorted(((i,len(words & live_sources.words(r['focus']+' '+r['note']))) for i,r in enumerate(candidates)),
                    key=lambda v:-v[1])
    out=[]
    for i,score in hits:
        r=candidates[i]
        if score and not any(v['note']==r['note'] for v in out):out.append(r)
        if len(out)==3:break
    return out


def valid(engine,target,role,rows):
    if not rows:return True
    with engine.lock:
        current=pool(engine,target,role)
        return all(r in current for r in rows)


def attach(ctx,rows):
    if rows:ctx['priorExperience']=[{k:r[k] for k in ('focus','note','at')} for r in rows]


def record(board,role,rows):
    if rows:
        from collaboration import notebook
        notebook(board,role)['lastReuse']=dict(at=now(),keys=[r['token'] for r in rows])


def describe_sources(engine,job,role,book):
    receipt=book.pop('lastReuse',None)
    if not job or not receipt:return
    items=[]
    for row in pool(engine,job,role):
        if row['token'] in receipt['keys']:
            items.append(dict(job=row['job'],role=row['role'],at=row['at'],focus=row['focus'],note=row['note']))
    book['borrowed']=dict(at=receipt['at'],count=len(receipt['keys']),items=items)

def grants(engine):
    """List active and suspended permissions, keeping unavailable text out of the index."""
    from collaboration import NAMES
    rows=[]
    for job in engine.jobs.values():
        for role,book in job.get('team',{}).get('roles',{}).items():
            for row in book.get('memory',[]):
                share=row.get('reuse')
                if not share:continue
                item=dict(row)
                describe(engine,job,role,item)
                target=engine.jobs.get(share.get('target'))
                scope='本空间当前及以后所有获准课题'
                if share.get('target'):
                    scope=target['topic'] if target and target_key(target)==share.get('targetKey') else '原接收课题已移除或变更目标'
                usable=item.get('reusable') and engine.team.policy['enabled']
                rows.append(dict(id=job['id'],topic=job['topic'],role=role,name=NAMES.get(role,role),
                    entry=row['id'],revision=item['revision'],token=share['token'],at=share['at'],scope=scope,
                    active=bool(usable),focus=row['focus'] if usable else '',note=row['note'] if usable else ''))
    return sorted(rows,key=lambda r:-r['at'])
