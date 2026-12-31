"""Replace a study atomically. Keep the last two generations and all cited documents."""
import copy
import json
import re
import time

from lead_priority import routes

from verification import canonical, clean, fp, now, pack, query


def public_topic(raw):
    if not isinstance(raw,str) or not 1<=len(raw.strip())<=160:
        raise ValueError('研究问题请填写 1 至 160 字。')
    text=clean(raw,160)
    # query() clips at 90 for a platform search. Validate the *whole* model input as well.
    if not query(text) or re.search(r'://|@|cookie|password|bearer|token\s*[:=]|密码|验证码|密钥|\b\d{7,}\b|[a-z0-9_-]{32,}',text,re.I):
        raise ValueError('请去掉私人信息、账号、凭据或链接，再同步研究目标。')
    return text


def prefix(key):
    return 'goal-history:'+key+':'


def replan(engine,old,topic,epoch):
    # No old plan, role conversations, scheduled work, or previous tool output is active.
    j={k:copy.deepcopy(old[k]) for k in ('id','cfg','round','reads','count','spent','history','track','auto')}
    engine.blank(j)
    j.pop('studyPolicy',None);j.pop('stopReason',None)
    j.update(topic=topic,priorMethods=routes(old),goalId=epoch,focus='',parent='root',routes=[],seen=[],asked=[],queue=[],
             phase='plan',cursor=0,attempts=0,delay=0,missed=[],private=[],private_checked=True,
             findings=[],signature=engine.signature,review_after=0,filtering=False)
    seed=engine.add(j,topic,topic,'root','新研究问题，重新规划',key='r'+fp(j['id'],epoch),priority=12)
    if not seed:raise ValueError('无法用这个问题建立公开检索计划。')
    seed.update(label=topic,stage='seed',firstTurn=True)
    sites=set(j['cfg']['sites'])-{'qq'}
    labels={b['id']:b['label'] for b in old['front']}
    # Re-screen prior claims before any can appear as answers to the new question.
    for f in old['findings']:
        if f.get('raw') or not f.get('support') or any(x.get('source') not in sites for x in f['support']+f.get('against',[])):
            continue
        row=copy.deepcopy(f)
        for k in ('relevance','considered','sense','interpretation'):row.pop(k,None)
        row.update(route=seed['id'],priorRoute=f.get('priorRoute') or labels.get(f['route'],''),initialReviewDone=True)
        j['findings'].append(row)
    # Only actual cited leads may cross the boundary. No inherited query, approval or priority.
    for b in old['front']:
        ref=b.get('newRef') or b.get('ref')
        if not ref or b.get('bridge') or b['status'] not in ('review','pending','ready','running','waiting','held'):continue
        if ref.get('source') not in sites or b['label'].casefold() not in ref.get('quote','').casefold():continue
        item=engine.add(j,b['label'],b['label'],seed['id'],'旧问题的线索，按新问题复核',copy.deepcopy(ref))
        if item:item.update(priorRoute=b.get('priorRoute') or labels.get(b['parent'],''),carried=True)
    j['reused']=dict(records=len(j['findings']),leads=len(j['front'])-1)
    engine.scope(j)
    return j


def change(engine,old,request,paused):
    if old['auto']:raise ValueError('只有指定课题支持修改研究目标。')
    if (request.get('expectedTopic')!=old['topic'] or request.get('expectedGoal')!=old.get('goalId','')
        or request.get('expectedStatus')!=old['status']):
        raise ValueError('研究问题或状态已改变，请重新打开编辑窗口。')
    key=old['id']
    epoch=str(time.time_ns())
    prior=old.get('goalHistory',[])
    restore=request.get('op')=='goal-restore'
    if restore:
        chosen=next((v for v in prior if v['version']==request.get('version')),None)
        if not chosen:raise ValueError('未找到这个研究版本。')
        with engine.con() as con:
            entry=con.execute('select v from settings where k=?',(prefix(key)+chosen['version'],)).fetchone()
        if not entry:raise ValueError('该版本已不可用。')
        j=json.loads(entry[0])
        if j['id']!=key:raise ValueError('历史版本不匹配。')
        j.update(goalId=epoch,restoredFrom=chosen['goalId'],cfg=copy.deepcopy(old['cfg']),filtering=False,review_after=0,
                 round=max(j['round'],old['round']),spent=max(j['spent'],old['spent']))
        for b in j['front']:
            if b['status']=='running':b.update(status='ready',delay=0)
        for task in j.get('team',{}).get('tasks',[]):
            if task['status']=='running':task.update(status='ready',delay=0)
        prior=[r for r in prior if r!=chosen]
        topic=j['topic']
    else:
        topic=public_topic(request.get('topic'))
        if topic==old['topic']:raise ValueError('当前已经是这个研究问题。')
        j=replan(engine,old,topic,epoch)
    if any(x is not old and canonical(x['topic'])==canonical(topic) for x in engine.jobs.values()):
        raise ValueError('已有同名研究，请先核对目标。')
    # Never unpause a study or enable tracking as a side effect of a rename.
    status='paused' if old['status']=='paused' or request.get('block') or not old['cfg']['ai'] else 'running'
    if restore and old['status']=='quota':status='quota'
    j.update(track=old['track'],status=status,delay=old.get('delay',0) if status=='quota' else 0)
    j['hint']=('已恢复研究版本' if restore else '已更新研究目标')+('，继续追查后执行' if status=='paused' or paused else '，等待调度')
    engine.log(j,('恢复研究目标' if restore else '更改研究目标')+' · '+topic)
    previous=dict(topic=old['topic'],version=epoch,at=now(),goalId=old.get('goalId',''))
    j['goalHistory']=[previous,*prior[:1]]
    j['rev']=max(old['rev']+1,time.time_ns()//1000)
    with engine.con() as con:
        con.execute('insert into settings values (?,?)',(prefix(key)+epoch,pack(old)))
        con.execute('delete from settings where substr(k,1,?)=? and k not in (?,?)',
                    (len(prefix(key)),prefix(key),prefix(key)+epoch,prefix(key)+prior[0]['version'] if prior else ''))
        con.execute("insert or replace into jobs values (?,?)",(key,pack(j)))
    # Requests already in progress reference the previous object. Engine.still rejects their results.
    engine.jobs[key]=j
    engine.wake.set()
    return j
