"""Read-only tools, scoped to this turn. Registry feeds the UI and model alike."""
import json
import re
from urllib.parse import urlsplit
from datetime import datetime

# Local snapshot reads do not need access to the research database.
LOCAL={
 'list_maps':'列出导图','read_map':'读取导图结构','find_nodes':'查找节点和说明',
 'read_node':'读取节点与依据','trace_node':'追溯导图节点路径','list_children':'列出子节点',
 'search_library':'检索本机摘录','read_excerpt':'读取摘录详情','semantic_search':'语义匹配摘录',
 'list_jobs':'列出课题','read_log':'读取带时间的研究记录','read_queue':'查看待探索排名',
 'read_status':'查看后台与线程','read_budget':'查询探索额度','list_sources':'查看启用来源',
 'read_search':'核对已授权的单次检索结果','read_memory':'查找已授权记忆','read_goals':'读取已授权长期方向',
 'search_notes':'检索已授权笔记','read_brief':'查阅当前简报',
}
RESEARCH={
 'search_knowledge':'统一检索成果与相关证据','read_workspace':'查看共享研究任务、缺口和答复','read_decisions':'查看研究决策记录',
 'read_study':'读取研究目标、进度与追踪状态','find_leads':'查找线索（含存档与已完成）',
 'read_score':'核对评分明细与排名','trace_lead':'追溯线索发现路径',
 'compare_leads':'比较多条线索及原话','related_leads':'查找相关或重复的调查方向',
 'search_findings':'检索研究结论','read_finding':'核对结论的支持与反对证据',
 'list_disputes':'查看分歧及待核实结论','read_agents':'查看协作记录与任务状态',
 'search_originals':'搜索已采集的公开正文、评论与字幕','read_original':'读取指定原文片段'
}
READS={**LOCAL,**RESEARCH}
PROPOSALS={'search':'单次公开检索','launch':'新建研究','explore':'自主探索','resume':'继续课题',
 'pause':'暂停课题','open':'打开导图','prioritize':'优先追查线索','rename_map':'修改导图标题',
 'add_node':'添加节点','edit_node':'编辑节点','move_node':'移动节点','remove_node':'移除节点',
 'organize_map':'整理导图','export_map':'导出导图','draft_note':'起草笔记'}
def granted(work,tools):
    # Only the local UI supplies this turn's scope. A malformed scope grants nothing.
    if 'toolGrants' not in work:return dict(tools)
    names=work['toolGrants']
    if not isinstance(names,list) or not all(isinstance(s,str) for s in names):return {}
    allowed=set(names)
    return {name:title for name,title in tools.items() if name in allowed}

def available(work,data,engine):
    tools=dict(READS)
    if not engine:
        for name in (*RESEARCH,'semantic_search'):tools.pop(name,None)
    if not work.get('personal'):
        for name in ('read_goals','read_memory','search_notes'):tools.pop(name,None)
    if not work.get('publicReceipt'):tools.pop('read_search',None)
    if not data.get('article'):tools.pop('read_brief',None)
    if engine:
        import semantic_index
        if not semantic_index.ready():tools.pop('semantic_search',None)
    return granted(work,tools)

def norm(s):
    return re.sub(r'[\W_]+','',str(s or '').casefold())

def terms(s):
    tokens=set()
    for t in re.findall(r'[a-z0-9]+|[\u3400-\u9fff]+',str(s or '').casefold()):
        if t.isascii():tokens.add(t)
        else:tokens.update(t[i:i+2] for i in range(len(t)-1))
    return tokens

def instant(t):
    return datetime.fromtimestamp(t).strftime('%Y-%m-%d %H:%M:%S') if type(t) in (int,float) and 0<t<4102444800 else ''

def page(tool,items,count=None,**other):
    off=offset(tool)
    result=[];chars=0
    for x in items[off:off+20]:
        n=len(json.dumps(x,ensure_ascii=False))
        if chars+n>5400 and result:break
        result.append(x);chars+=n
    total=len(items) if count is None else count
    return dict(action=tool['action'],count=total,items=result,
                nextOffset=off+len(result) if result and off+len(result)<total else None,**other)

def offset(tool):
    v=tool.get('offset')
    return min(v,1000000) if type(v)==int and v>=0 else 0

def url_of(r):
    url=r.get('url','')
    try:
        u=urlsplit(url)
        if u.scheme=='https' and u.hostname and not u.username and not u.password:
            return url[:500]
    except ValueError:pass
    return ''

def citation(r):
    return dict(title=r.get('title','')[:110],platform=r.get('source'),kind=r.get('kind'),
        quote=(r.get('quote') or '')[:360],url=url_of(r),second=r.get('second'),
        **{k:r[k] for k in ('postNumber','replyTo') if k in r})

def lookup(tool,work,data=None,engine=None):
    data=data or {}
    action=tool['action'];target=tool.get('id');node=tool.get('node')
    raw=str(tool.get('query') or '').strip()[:110];q=norm(raw)
    maps=[m for m in work.get('maps',[]) if not target or m['id']==target]
    jobs=[j for j in work.get('jobs',[]) if not target or j['id']==target]
    library=work.get('library',[])
    runtime=data.get('runtime') or {}
    items=[]
    if action=='list_maps':
        items=[dict(id=m['id'],title=m['title']) for m in maps if q in norm(m['title'])]
    elif action=='list_jobs':
        items=[dict(id=j['id'],title=j['title'],status=j['status']) for j in jobs if q in norm(j['title'])]
    elif action in ('read_map','find_nodes','list_children'):
        items=[dict(id=m['id'],node=n['node'],parent=n['parent'],title=n['title'])
               for m in maps for n in m['nodes'] if q in norm(n['title']+' '+n.get('description',''))
               and (action!='list_children' or n['parent']==(node or 'root'))]
    elif action in ('read_node','trace_node'):
        for m in maps:
            nodes={n['node']:n for n in m['nodes']}
            n=nodes.get(node)
            if not n:continue
            if action=='read_node':
                items.append(dict(id=m['id'],**n,sources=[s for s in library if s['ref'] in n.get('refs',[])][:8]))
            else:
                seen=set();chain=[]
                while n and n['node'] not in seen:
                    seen.add(n['node']);chain.append(dict(node=n['node'],title=n['title']))
                    n=nodes.get(n['parent'])
                items.extend(reversed(chain))
    elif action in ('search_library','read_excerpt','semantic_search'):
        if action=='semantic_search':
            if not raw or not engine:return page(tool,[],error='需要 query 和已启用的本地向量模型')
            import semantic_index
            rows=[dict(id=s['ref'],name=s['name'],quote=s['quote']) for s in library[:4000]]
            found=semantic_index.search(engine.root,raw,rows,limit=12)
            bank={s['ref']:s for s in library}
            items=[dict(bank[x['id']],similarity=round(x['score'],3)) for x in found['items']]
        else:
            items=[s for s in library if (s['ref']==tool.get('ref') if action=='read_excerpt'
                   else q in norm(s['name']+' '+s['quote']))]
    elif action=='read_log' or (action=='read_queue' and not engine):
        field='log' if action=='read_log' else 'queue'
        items=[dict(id=j['id'],entry=x) for j in jobs for x in j.get(field,[]) if q in norm(x)]
    elif action=='read_status':
        items=[{k:runtime[k] for k in ('connected','backend','paused','enabledJobs','activeThreads','researchAllowed','totalJobs') if k in runtime}]
    elif action=='read_budget':
        if runtime.get('usage'):items=[runtime['usage']]
    elif action=='list_sources':
        items=[dict(platform=x) for x in runtime.get('sites',[]) if x!='qq']
    elif action in ('read_goals','read_memory','search_notes') and work.get('personal'):
        rows={'read_goals':[data.get('pursuit')],'read_memory':data.get('memory',[]),'search_notes':work.get('notes',[])}
        items=[dict(text=str(x)[:800]) for x in rows[action] if x and q in norm(x)]
    elif action=='read_search':
        items=[dict(ref=x['id'],name=x['title'],platform=x['source'],kind=x['kind'],quote=x['quote'])
               for x in work.get('publicReceipt',{}).get('records',[]) if x.get('source')!='qq' and q in norm(x['title']+x['quote'])]
    elif action=='read_brief':
        story=data.get('article') or {}
        items=[dict(text=str(x)[:700]) for x in [story.get('title'),story.get('intro'),*story.get('paragraphs',[])] if x and q in norm(x)]
    elif action in RESEARCH or action=='read_queue':
        if not engine or not jobs:return page(tool,[],error='该课题不在当前授权范围内')
        return research_read(engine,jobs,tool,q)
    else:return page(tool,[],error='当前会话未开放该工具')
    return page(tool,items)


def originals(engine,allowed,tool):
    # Membership, enabled site and record id must all match, including on direct reads.
    target=tool.get('doc')
    single=tool['action']=='read_original'
    query=str(tool.get('query') or '').strip()[:100]
    if (single and not target) or (not single and not query):
        return page(tool,[],error='请指定 doc' if single else '请指定公开关键词 query')
    items=[]
    with engine.con() as con:
        for jid,sites in allowed.items():
            if not sites:continue
            where=['m.job=?',"json_extract(d.body,'$.source') IN ("+','.join('?' for _ in sites)+")"]
            args=[jid,*sites]
            if single:
                where.append('d.id=?');args.append(target)
            else:
                where.append("(instr(lower(json_extract(d.body,'$.body')),lower(?)) OR instr(lower(json_extract(d.body,'$.title')),lower(?)))")
                args.extend([query,query])
            for key in ('source','kind'):
                if tool.get(key):
                    where.append("json_extract(d.body,'$."+key+"')=?");args.append(tool[key])
            sql='SELECT d.id,d.body FROM members m JOIN docs d ON d.id=m.doc WHERE '+' AND '.join(where)+' ORDER BY m.rowid DESC LIMIT 121'
            seen=set()
            for doc,body in con.execute(sql,args):
                if doc in seen:continue
                seen.add(doc)
                row=json.loads(body);text=row.get('body') or ''
                start=max(0,text.casefold().find(query.casefold())-100)
                if single:
                    for i in range(0,len(text),800):
                        items.append(dict(id=jid,doc=doc,part=i//800+1,**citation(row),text=text[i:i+800]))
                else:items.append(dict(id=jid,doc=doc,**citation(dict(row,quote=text[start:start+360]))))
    return page(tool,items,limited=len(items)>=121)

def research_read(engine,jobs,tool,q):
    from lead_priority import PUBLIC
    ids={x['id'] for x in jobs}
    action=tool['action']
    active=tool.get('route')
    with engine.lock:
        studies=[j for k,j in engine.jobs.items() if k in ids]
        allowed={j['id']:PUBLIC.intersection(j['cfg']['sites']).intersection(engine.prefs.get('sites',j['cfg']['sites'])) for j in studies}
        if action=='read_decisions':
            rows=[dict(job=k,at=instant(r['at']),memory=r.get('memory',''),selected=[s for s in r['selected'] if s['job'] in ids]) for k,b in engine.decisions.books.items() if k in ids for r in reversed(b.get('history',[]))]
            return page(tool,rows)
        if action not in ('search_originals','read_original','search_knowledge','read_workspace'):
            return study_items(engine,studies,allowed,tool,q,active)
    if action in ('search_knowledge','read_workspace'):
        import research_space
        rows=research_space.records(engine,ids)
        if action=='read_workspace':rows=[x for x in rows if x['kind'] in ('缺口','报告','调查中','协作','分歧','未完成','待定','已安排')]
        out=research_space.search(engine,str(tool.get('query') or '')[:150],rows,limit=max(100,offset(tool)+20))
        return page(tool,out['items'],out['count'])
    return originals(engine,allowed,tool)

def study_items(engine,studies,allowed,tool,q,active):
    a=tool['action'];items=[]
    if a in ('trace_lead','read_score','related_leads','read_finding') and not (active or q or tool.get('finding')):
        return page(tool,[],error='请提供线索 route、结论 finding 或关键词 query')
    for j in studies:
        jid=j['id'];sites=allowed[jid]
        def ok(r):return bool(r and r.get('source') in sites)
        def permitted(b):
            return (b.get('status')!='ignored' and (not b.get('ref') or ok(b['ref']))
                    and (not b.get('newRef') or ok(b['newRef'])))
        leads={b['id']:b for b in j['front'] if permitted(b)}
        ready=sorted([b for b in leads.values() if b['status']=='ready'],key=lambda b:engine.rank(j,b),reverse=True)
        ranks={}
        for scope in ('world','map'):
            for i,b in enumerate(x for x in ready if (x.get('scope') or 'map')==scope):
                ranks[b['id']]=i+1
        def brief(b):
            r=b.get('rating') or {}
            return dict(id=jid,route=b['id'],title=b['label'],parent=b['parent'],status=b['status'],
                        scope=b.get('scope'),stage=b.get('stage'),rank=ranks.get(b['id']),tier=r.get('tier'),
                        points=r.get('points'),director=b.get('director'),priority=r.get('priority'))
        if a=='read_study':
            items.append(dict(id=jid,question=j['topic'],round=j['round'],status=j['status'],tracking=j['track'],
                              sites=sorted(sites),waiting=len(ready),mapWaiting=sum(b.get('scope')=='map' for b in ready),
                              running=sum(b['status']=='running' for b in leads.values())))
        elif a=='read_agents':
            for t in reversed(j.get('team',{}).get('tasks',[])):
                if t.get('route') and t['route'] not in leads:continue
                items.append(dict(id=jid,role=t.get('role'),sender=t.get('sender'),status=t.get('status'),
                                  started=instant(t.get('started')),finished=instant(t.get('finished')),route=t.get('route')))
        elif a in ('search_findings','read_finding','list_disputes'):
            for f in reversed(j['findings']):
                if f.get('raw') or f.get('route') not in leads or not f.get('support'):continue
                if not all(ok(x) for x in f['support']+f.get('against',[])):continue
                if tool.get('finding') and f.get('id')!=tool['finding']:continue
                if active and f.get('route')!=active:continue
                if q and q not in norm(f['name']+f['statement']):continue
                if a=='list_disputes' and not f.get('against') and f.get('state')=='有独立印证':continue
                hit=dict(id=jid,finding=f.get('id'),route=f['route'],title=f['name'],text=f['statement'][:360],
                         state=f.get('state'),at=instant(f.get('at')))
                if a=='read_finding':
                    for k in ('support','against'):hit[k]=[citation(x) for x in f.get(k,[])[:2]]
                items.append(hit)
        elif a=='related_leads':
            seed=leads.get(active) or next((b for b in leads.values() if norm(b['label'])==q),None)
            def features(b):return terms(b['label']+' '+(b.get('rating') or {}).get('investigation',''))
            keys=features(seed) if seed else terms(q)
            nearby=[]
            for b in leads.values():
                if b is seed:continue
                overlap=keys&features(b)
                sibling=bool(seed and b['parent'] and seed['parent']==b['parent'])
                if overlap or sibling:
                    nearby.append((len(overlap)+int(sibling),dict(brief(b),sameParent=sibling,shared=sorted(overlap)[:6],
                                  question=(b.get('rating') or {}).get('investigation',''))))
            items.extend(x for _,x in sorted(nearby,key=lambda z:-z[0])[:24])
        elif a in ('read_queue','read_score','trace_lead','find_leads','compare_leads'):
            for b in ready if a=='read_queue' else leads.values():
                if active and active!=b['id']:continue
                if tool.get('scope') and b.get('scope')!=tool['scope']:continue
                if a=='compare_leads' and b['id'] not in (tool.get('routes') or []):continue
                r=b.get('rating') or {}
                if q and q not in norm(b['label']) and q not in norm(r.get('investigation')):continue
                item=brief(b)
                if a=='trace_lead':
                    path=[];p=b;seen=set()
                    while p and p['id'] not in seen and len(path)<24:
                        seen.add(p['id']);path.append(dict(route=p['id'],title=p['label']))
                        p=leads.get(p['parent'])
                    item['path']=path[::-1]
                if a in ('read_score','trace_lead','compare_leads'):
                    ref=b.get('newRef') or b.get('ref')
                    if ref:item['origin']=dict(citation(ref),doc=ref.get('key'))
                    item.update(question=r.get('investigation'),tierReason=r.get('tierReason'),method=r.get('methodName'),
                                evidence=r.get('evidence'),queueSize=len(ready),decision=b.get('decision'))
                    if a=='read_score':
                        item.update(axes={k:v for k,v in r.get('scores',{}).items() if k!='trust'},
                                    evaluated=instant(r.get('evaluatedAt')),reviewed=r.get('features',{}).get('secondRead'),
                                    cap=r.get('cap'),probe=r.get('probe'),cost=r.get('cost'),gapBonus=r.get('gapBonus'),bonus=r.get('bonus'))
                items.append(item)
    return page(tool,items)

