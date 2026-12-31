"""Persistent work conversations in the job journal. Caller holds the engine lock."""
from verification import now

LIVE = {'ready', 'running', 'waiting'}
OPEN = LIVE | {'paused'}


def key(task):
    return task.get('session') or task['id']


def attach(task, previous=None):
    task['session'] = key(previous) if previous else task['id']
    task['turn'] = previous.get('turn', 1)+1 if previous else 1
    event(task, '排队')


def event(task, label, **details):
    task.setdefault('events', []).append(dict(at=now(), label=label, **details))
    task['events'] = task['events'][-32:]


def related(board, task):
    return [t for t in board['tasks'] if key(t)==key(task)]


def context(board, task, role, sites):
    # Only this conversation's replies are recent. Explicitly distilled notes
    # from other turns of the same specialty are separate from raw context.
    recent = [dict(at=t['finished'], focus=t['goal'], note=t['report'])
              for t in related(board, task) if not t.get('historyCleared') and t.get('report') and t.get('finished')
              and set(t.get('sources', [])) <= sites]
    notes = [n for n in board['roles'].get(role, {}).get('memory', [])
             if n.get('experience') and set(n.get('sources', [])) <= sites]
    return recent[-5:], notes


def parents(task):
    return {p for p in [task.get('parent'),*task.get('subscribers',[])] if p}


def children(board, task_id):
    return [t for t in board['tasks'] if task_id in parents(t)]


def descendants(board, task_id):
    # A reused artifact may precede its second parent in creation order.
    todo=[task_id]
    seen=set()
    while todo:
        node=todo.pop()
        if node in seen:continue
        seen.add(node)
        todo.extend(t['id'] for t in children(board,node))
    return seen


def inbox(board, task, role):
    ids = {t['id'] for t in related(board, task)}
    if task.get('merge'):
        ids.update(t['id'] for t in children(board,task['parent']))
    return [m for m in board['mail'] if m['to']==role and (
        not m.get('task') or m['task'] in ids or m['kind']=='note')][-12:]


def change(task, op):
    state = task['status']
    if op=='team-pause' and state in LIVE:
        task.update(status='paused', pausedAt=now(), previous=state)
        event(task,'已暂停')
    elif op=='team-resume' and state=='paused':
        waiting = task.pop('previous',None)=='waiting' and task.get('delay',0)>now()
        task.update(status='waiting' if waiting else 'ready')
        if not waiting:task['delay']=0
        event(task,'恢复排队')
    elif op=='team-stop' and state in OPEN:
        task.update(status='cancelled',finished=now())
        task.pop('lookups',None)
        event(task,'已结束')
    else:
        raise ValueError('会话状态已改变，请刷新后重试')
    # A pause immediately followed by a resume must still invalidate a late response.
    task['generation']=task.get('generation',0)+1


def trim(board):
    # Keep the full dependency chain and history of unfinished work, even through
    # planning cycles in which other tasks have already finished.
    tasks=board['tasks']
    if len(tasks)<=48:return
    keep={key(t) for t in tasks[-48:] if t['status'] in OPEN}
    keep.update(key(t) for t in tasks if t['status'] in OPEN)
    index={t['id']:t for t in tasks}
    # Preserve both sides of a shared dependency even if only one parent is unfinished.
    previous=-1
    while len(keep)!=previous:
        previous=len(keep)
        for t in tasks:
            owners={key(index[p]) for p in parents(t) if p in index}
            if key(t) in keep or owners & keep:
                keep.update(owners)
                keep.add(key(t))
    board['tasks']=[t for t in tasks[:-48] if key(t) in keep]+tasks[-48:]

def route_key(j,route):
    from verification import fp
    return 'path'+fp(j['id'], j.get('goalId'), route['id'], route.get('created'))


def route_notes(board,j,route,role):
    current=board.get('routes',{}).get(route_key(j,route),{})
    if not set(current.get('sources',[]))<=set(j['cfg']['sites']):return []
    return current.get('turns',{}).get(role,[])


def record_route(board,j,route,role,entry):
    routes=board.setdefault('routes',{})
    token=route_key(j,route)
    current=routes.pop(token,{})
    if set(current.get('sources',[]))!=set(j['cfg']['sites']):
        current=dict(sources=list(j['cfg']['sites']))
    turns=current.setdefault('turns',{})
    turns[role]=(turns.get(role,[])+[entry])[-5:]
    current.update(role=role,at=entry['at'])
    routes[token]=current
    # Evict only inactive temporary contexts. Findings and role notebooks are independent.
    if len(routes)>128:
        keep={route_key(j,b) for b in j['front'] if b['status'] in ('running','waiting') or b.get('userHold')}
        for k in list(routes):
            if len(routes)<=128:break
            if k not in keep:del routes[k]


def visible_routes(board,j):
    from research_space import safe
    from collaboration import PUBLIC
    if not j:return []
    items=[]
    for b in j['front']:
        if b['status'] not in ('waiting','running') and not b.get('userHold'):continue
        if not safe(b,set(j['cfg']['sites']) & PUBLIC):continue
        token=route_key(j,b)
        current=board.get('routes',{}).get(token,{})
        items.append(dict(session=token,id=b['id'],label=b['label'],status='paused' if b.get('userHold') else b['status'],
                          hint=b.get('hint',''),stage=b.get('stage'),lastRole=current.get('role'),
                          query=b.get('q',''),started=b.get('started',0)//1000000))
    return items
