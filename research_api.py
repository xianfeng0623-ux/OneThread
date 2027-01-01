"""Local-only commands. Stored evidence is distinct from editable mind cards."""
import re,time,threading,copy,contextlib
import desktop_conditions
import semantic_index,chat_tools,research_goal,study_policy
from mind_sort import MindEditor
from briefing import Desk
from taxonomy import Atlas
from frontier import Frontier,choices,now,model,src,query,fp

class Research:
    def __init__(self,root=None,video_source=None):
        self.windows=desktop_conditions.Windows()
        self.leases={};self.resident=video_source is not None
        self.synced=False;self.paused=False;self.closing=False
        self.engine=e=Frontier(root,host_alive=self.alive)
        with e.con() as c:
            self.paused=bool(c.execute("select 1 from settings where k='global-pause'").fetchone())
        if 'studyReserve' in e.prefs:model.configure(e.prefs['limit'],e.prefs['studyReserve'])
        self.search=chat_tools.Search(self)
        self.mind=MindEditor(self)
        e.check_minds=self.mind.check
        self.editor=Desk(self,video_source)
        self.atlas=Atlas(e,video_source or (lambda:[]))
        if self.resident:self.atlas.start()
        from channels import Channels
        self.channels=Channels(self)
        e.start();self.channels.worker.start();self.channels.reviewer.start()
    def waiting(self):
        if self.resident and self.synced and hasattr(self,'channels'):
            return desktop_conditions.waiting(self.channels.cfg,self.leases)
        return ''
    def alive(self):
        return not self.closing and not self.paused and (self.synced and not self.waiting() if self.resident else any(v>time.monotonic() for v in list(self.leases.values())))
    def pause_all(self,value):
        with self.engine.lock:
            with self.engine.con() as c:
                if value:c.execute("insert or replace into settings values ('global-pause','1')")
                else:c.execute("delete from settings where k='global-pause'")
            if value:self.search.stop()
            self.paused=bool(value);self.atlas.seq+=1
            self.channels.invalidate()
            self.atlas.trigger.set();self.engine.wake.set()
    def status(self):
        with self.engine.lock:
            return dict(resident=self.resident,waiting=self.waiting(),roaming=len(self.channels.occupied),preflight=bool(self.channels.checking),paused=self.paused,synced=self.synced,
                        jobs=sum(j['status']=='running' for j in self.engine.jobs.values()),
                        active=sum(not f.done() for f in self.engine.live.values()),closing=self.closing,**chat_tools.runtime(self))
    def decide(self,j,d):
        f=next((v for v in j['findings'] if v['id']==d['finding']),None)
        if not f:raise ValueError('没有找到相关判断')
        import knowledge_life
        reason=knowledge_life.decide(j,f,d)
        self.engine.log(j,'人工复核 · '+f['name']+' · '+reason)
    def snapshot(self,j):
        v={k:j[k] for k in ('rev','id','topic','auto','track','status','hint','round','count','spent','runs','history','private','crossings','delay','cfg')}
        v['routes']=[{k:x for k,x in b.items() if k not in ('material','done','previewCache')} for b in j['front'] if b['status']!='ignored']
        for b in v['routes']:
            b['queueBias']=study_policy.bias(j,b)
        import research_space
        v['sharedWork']=[r for r in (research_space.records(self.engine,{j['id']}) if self else []) if r['kind'] in ('缺口','协作','报告','分歧','未完成')][-60:]
        v['limits']=study_policy.progress(j,True)
        v['stopReason']=j.get('stopReason','')
        v['directorPlan']=j.get('directorPlan')
        v['filtering']=j.get('filtering',False)
        v.update(goalId=j.get('goalId',''),goalHistory=j.get('goalHistory',[]),reused=j.get('reused'),restoredFrom=j.get('restoredFrom'))
        accepted={b['id'] for b in v['routes'] if b['status'] not in ('review','pending','archive')}
        import knowledge_life
        v['findings']=[dict(f,lifeKey=knowledge_life.state(f),noticeKey=knowledge_life.notice_key(f)) for f in j['findings'] if not f.get('raw') and f['route'] in accepted and f.get('relevance') in ('direct','adjacent')]
        v['reads']=[{k:y for k,y in x.items() if k!='titles'} for x in j['reads'][-160:]]
        return copy.deepcopy(v)
    def handle(self,d):
        op=d.get('op');sid=str(d.get('window',''))
        if not re.fullmatch('[A-Za-z0-9_-]{4,80}',sid):raise ValueError('窗口编号无效')
        e=self.engine
        if op=='today-page':return self.channels.news_page(d)
        if op=='platform-log':return e.reader.journal.view(d.get('offset',0))
        if op=='article-originals':
            import longform
            return longform.originals(self,d)
        if op in ('article-preview','article-write'):
            import longform
            return longform.command(self,d)
        if op=='workbook':
            from workbook import export
            return export(d.get('rows'))
        if op=='decision-talk':return e.decisions.consult(d)
        if op=='chat-search':return self.search.run(d)
        with e.lock:
            if self.closing:raise ValueError('一线千寻正在退出')
            if isinstance(op,str) and op.startswith('team'):
                return self.engine.team.command(d)
            self.windows.touch(self.leases,sid,op,d.get('windowSeq'))
            if op=='leave':
                return {'closed':True}
            self.leases={k:t for k,t in self.leases.items() if t>time.monotonic()}
            if op!='sync' and 'interests' in d:e.set_interest(d['interests'])
            if op in ('settings','poll') and self.resident and 'interests' in d:
                limit=d.get('limit',e.prefs.get('limit',500)) if op=='settings' or 'studyReserve' not in e.prefs else e.prefs['limit']
                if type(limit)!=int or not 1<=limit<=100000:raise ValueError('额度无效')
                self.synced=True
                self.atlas.config(d.get('semantic') is True,d.get('autoAtlas') is True,limit)
            if op in ('settings','poll') and d.get('block'):self.search.stop()
            if op in ('settings','poll','brief-write','intro-write'):
                self.editor.update(d)
            if op in ('settings','poll','mind-organize'):
                self.mind.update(d)
                e.can_semantic=d.get('semantic') is True
            if op=='decision':
                if d.get('block') and d.get('action')=='force':raise ValueError('请先开启研究权限')
                e.decisions.control(d)
            if op=='doc':return {'doc':e.doc(d['key'])}
            id=d.get('id','')
            if op in ('settings','poll'):
                self.channels.allowed=d.get('autoExplore') is True and not d.get('block') and d.get('semantic') is True
            if op=='roam-record':return dict(event=self.channels.record(d.get('event')))
            if op=='channel-config':self.channels.command(d)
            elif op=='decision':pass
            elif op in ('brief-write','intro-write'):
                self.editor.assign('brief' if op=='brief-write' else 'intro',id)
            elif op=='mind-restore':
                self.mind.restore(e.jobs.get(id),d.get('version'),d.get('expected'))
            elif op=='mind-organize':
                self.mind.request(e.jobs.get(id),d.get('preference',''))
            elif op in ('goal-change','goal-restore'):
                j=e.jobs.get(id)
                if not j:raise ValueError('研究已经移除，请刷新。')
                research_goal.change(e,j,d,self.paused)
                # Decisions are bound to the research question, not its display title.
                import json
                from verification import pack
                current=e.jobs[id]
                saved=e.decisions.books.pop(id,None)
                with e.con() as c:
                    prefix='previous-decision:'+id+':'
                    if saved:c.execute('insert or replace into settings values (?,?)',(prefix+str(j.get('goalId','')),pack(saved)))
                    c.execute('delete from settings where k=?',('decision:'+id,))
                    if op=='goal-restore':
                        row=c.execute('select v from settings where k=?',(prefix+str(current.get('restoredFrom','')),)).fetchone()
                        if row:
                            e.decisions.books[id]=json.loads(row[0])
                            c.execute('insert or replace into settings values (?,?)',('decision:'+id,row[0]))
                    keep={prefix+str(x.get('goalId','')) for x in current.get('goalHistory',[])}
                    for (k,) in c.execute('select k from settings where substr(k,1,?)=?',(len(prefix),prefix)).fetchall():
                        if k not in keep:c.execute('delete from settings where k=?',(k,))
                self.mind.states.pop(id,None)
                self.mind.waiting.pop(id,None)
                self.mind.skip.pop(id,None)
            elif op=='chat-stop-search':
                self.search.stop()
            elif op=='chat-resume':
                j=e.jobs.get(id)
                if not j:raise ValueError('课题已经移除，请刷新')
                if self.paused or d.get('block'):raise ValueError('请先恢复后台并开启研究权限')
                if j['status']!=d.get('expected'):raise ValueError('课题状态已变化，请刷新')
                if j['status']=='running':raise ValueError('这个课题已经在运行')
                wallet=model.budget(e.prefs.get('limit',j['cfg']['limit']))
                if not wallet['remaining']:raise ValueError('今天的后续探索额度已用完')
                cfg=choices(e.prefs or j['cfg'])
                if not cfg.get('ai'):raise ValueError('研究权限未开启')
                e.launch(id,j['topic'],cfg,j['track'],auto=j['auto'])
            elif op=='global-pause':
                if 'expected' in d and self.paused!=d['expected']:raise ValueError('全局状态已经变化，请刷新')
                if type(d.get('value'))!=bool:raise ValueError('无效的暂停指令')
                self.pause_all(d.get('value') is True)
            elif op=='atlas-preview':return self.atlas.preview(d)
            elif op=='atlas-suggest':return self.atlas.suggest(d)
            elif op=='atlas-correct':self.atlas.correct(d)
            elif op=='atlas-resolve':self.atlas.resolve(d)
            elif op=='atlas-run':
                self.atlas.request()
            elif op=='atlas-restore':
                self.atlas.restore(d.get('version'),d.get('knownAtlas'))
            elif op=='launch':
                # Accept the legacy capped request from older frontends only.
                guide=d.get('guideCalls')
                calls=d.get('studyCalls')
                if calls is not None and (type(calls)!=int or not 1<=calls<=100000 or guide is not None):
                    raise ValueError('请输入 1 至 100000 的单题次数，或留空')
                if guide is not None:
                    if type(guide)!=int or not 1<=guide<=30 or d.get('track') or d.get('auto') or not d.get('fromChat'):
                        raise ValueError('新手调查需要全新的单次课题，请设置 1 至 30 次后续探索上限')
                if d.get('fromChat'):
                    if self.paused or d.get('block'):raise ValueError('请先恢复后台并开启研究权限')
                    if id in e.jobs:raise ValueError('该任务已存在')
                    if not isinstance(d.get('topic'),str) or len(d['topic'])>90 or not query(d['topic']):
                        raise ValueError('请仅填写可公开搜索的关键词')
                    if any(j['topic'].strip().casefold()==d['topic'].strip().casefold() for j in e.jobs.values()):
                        raise ValueError('已有同名课题，请在原课题中继续')
                cfg=choices(d['cfg'])
                if 'studyReserve' in e.prefs:
                    cfg.update({k:e.prefs[k] for k in ('limit','studyReserve','studySlots')})
                if not cfg['ai']:raise ValueError('请先授权探索模型')
                e.launch(id,d['topic'],cfg,d.get('track',False),d.get('focus',''),d.get('parent','root'),bool(d.get('auto')),**({'guide_calls':guide} if guide else {'study_calls':calls} if calls else {}))
            elif op=='settings':
                cfg=choices(d['cfg'])
                model.configure(cfg['limit'],cfg['studyReserve'])
                e.prefs=cfg;e.profile()
                wallet=model.budget(cfg['limit'])
                self.atlas.retry=0
                for j in e.jobs.values():
                    if cfg['group']!=j['cfg']['group']:j.update(private=[],private_checked=False)
                    if set(j['cfg']['sites'])!=set(cfg['sites']):
                        from collaboration import protect_sources
                        protect_sources(j,cfg['sites'])
                        for b in j['front']:
                            if b['stage']=='complete':continue
                            if b['status']=='running':b.update(status='ready',hint='来源已变更，重新核查')
                            if b['stage'] in ('extract','audit','scout'):
                                b.pop('material',None)
                                b['stage']='search' if not b.get('bridge') else 'extract'
                    j['cfg']=cfg.copy()
                    if j['status']=='quota' and wallet['remaining']:
                        j.update(status='running',delay=0,hint='重新分配探索额度',review_after=0)
                    if d.get('block'):j.update(status='paused',hint='模型权限已关闭')
                    e.save(j)
            elif op=='sync':pass
            elif op=='poll':
                if d.get('block'):
                    for j in e.jobs.values():
                        if j['status']!='paused':
                            j.update(status='paused',hint='模型权限已关闭');e.save(j)
            else:
                j=e.jobs.get(id)
                if not j:raise ValueError('未找到这个研究任务')
                if op=='drop':
                    j['status']='deleted'
                    del e.jobs[id]
                    e.decisions.books.pop(id,None)
                    with e.con() as c:
                        c.execute('delete from settings where k=?',('decision:'+id,))
                        prior='previous-decision:'+id+':'
                        c.execute('delete from settings where substr(k,1,?)=?',(len(prior),prior))
                    with e.con() as c:
                        c.execute('delete from jobs where id=?',(id,))
                        prefix=research_goal.prefix(id)
                        c.execute('delete from settings where substr(k,1,?)=?',(len(prefix),prefix))
                        c.execute('delete from acquisitions where job=?',(id,))
                        c.execute('delete from members where job=?',(id,))
                elif op=='study-policy':
                    study_policy.configure(j,d.get('policy',{}))
                    study_policy.check_pending(j)
                    e.log(j,'已更新探索方向和停止条件')
                elif op=='pause' and d.get('fromChat') and d.get('expected')!=j['status']:
                    raise ValueError('课题状态已变化，请刷新')
                elif op=='pause':j.update(status='paused',hint='已暂停，保留进度')
                elif op=='track':
                    if d.get('fromChat') and (d.get('expectedTrack')!=j['track'] or (d.get('value') and d.get('block'))):
                        raise ValueError('追踪设置或权限已变化，请刷新')
                    j['track']=bool(d['value'])
                elif op=='fact-history':
                    import knowledge_life
                    fact=next((f for f in j['findings'] if f['id']==d.get('finding') and not f.get('raw')),None)
                    if not fact:raise ValueError('原记录不存在')
                    return dict(records=knowledge_life.history(j,fact))
                elif op=='review':self.decide(j,d)
                elif op=='branch-control':
                    b=next((b for b in j['front'] if b['id']==d.get('route')),None)
                    if not b or b['status']!=d.get('expected') or ('expectedRev' in d and d['expectedRev']!=j['rev']):
                        raise ValueError('线索状态已改变，请刷新')
                    action=d.get('action')
                    if action=='hold' and b['status'] in ('ready','waiting','running','pending','review'):
                        b.update(userHold=b['status'],status='held',hint='你已暂停这条线索')
                    elif action=='release' and b.get('userHold'):
                        if d.get('fromChat') and d.get('block'):raise ValueError('研究权限已关闭')
                        if (id,b['id']) in e.live:raise ValueError('正在等这条线索的在途请求结束')
                        old=b.pop('userHold')
                        b.update(status='ready' if old=='running' else old,hint='已解除单条暂停')
                    elif action=='redirect':
                        text=query(d.get('text'))
                        if not text or d.get('block'):raise ValueError('请授权研究并填写可公开检索的问题')
                        fresh=e.add(j,text,text,b['id'],'用户指定的后续问题',priority=12)
                        if not fresh:raise ValueError('已有相同查询，请在原分支继续')
                        fresh.update(manual=True,scope=b.get('scope','map'))
                    else:raise ValueError('当前状态不支持此操作')
                    e.log(j,b['label']+' · '+dict(hold='单条暂停',release='解除单条暂停',redirect='新增调查方向')[action])
                elif op=='prioritize':
                    b=next((b for b in j['front'] if b['id']==d['route']),None)
                    if not b:raise ValueError('未找到分支')
                    if b.get('userHold'):raise ValueError('该线索已被手动暂停')
                    if d.get('fromChat'):
                        if self.paused or d.get('block'):raise ValueError('请先恢复后台并开启研究权限')
                        if d.get('expected')!=j['status'] or d.get('expectedRev',j['rev'])!=j['rev'] or b.get('manual') or b['status'] not in ('ready','waiting'):
                            raise ValueError('线索状态已变化，请刷新')
                        if not model.available(model.budget(j['cfg']['limit']),model.lane_for(j,b)):
                            raise ValueError('当前没有可用的后续探索额度')
                    if b['stage']=='complete':e.again(b)
                    if b['status']!='running':
                        if b['stage']=='preview':
                            b.pop('previewCache',None)
                            b['stage']='search'
                        b.update(status='ready',delay=0,priority=12,manual=True,decision='manual')
                    if j['status'] in ('done','running','queued'):j.update(status='running',hint='优先追查 · '+b['label'])
                else:raise ValueError('不支持的操作')
                if op!='drop':e.save(j)
            if op=='poll' and d.get('autoMind'):self.mind.check()
            if op!='sync':e.wake.set()
            rev=d.get('rev',{})
            budget=model.budget(e.prefs.get('limit',d.get('limit',500)))
            return dict(realGuide=True,studyCalls=True,channels=self.channels.view(budget),decisions=e.decisions.view(),editorial=self.editor.state(d.get('knownEdition')),mindEdits=self.mind.state(d.get('knownPlans',{})),runtime=self.status(),budget=budget,load=e.workload(),vector=semantic_index.ready(),atlas=self.atlas.state(d.get('knownAtlas')),ids=list(e.jobs),jobs=[self.snapshot(j) for j in e.jobs.values() if j['rev']!=rev.get(j['id'])],
                webReady=src.web_search.ready(),cfg=e.prefs or choices({'ai':True}),sites={k:src.LABEL[k] for k in src.DOMESTIC+src.ABROAD},
                used=budget['used'],fault=getattr(e,'fault',''))
    def close(self):
        self.closing=True
        self.engine.exit.set();self.engine.wake.set()
        self.channels.wake.set();self.channels.trace_wake.set()
        self.channels.worker.join(1);self.channels.reviewer.join(1)
        self.channels.pool.shutdown(wait=True)
        self.editor.close();self.mind.close();self.atlas.stop();self.engine.close()
