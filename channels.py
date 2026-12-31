"""Public, read-only discovery. Only the investigator consumes the handed-off question."""
import json, re, threading, html
from urllib.request import Request, build_opener, HTTPRedirectHandler
from verification import clean, fp, query, now, canonical
import model_bridge as model
import roam_preflight as pre
import roam_sessions as rs
import bili_profiles
import forum_feeds
from concurrent.futures import ThreadPoolExecutor

DEFAULT=dict(version=0,roamParallel=1,weights=rs.WEIGHTS,keepWorking=True,idleMinutes=0,tracePaused=False,roamPaused=True,parallel=3,start=0,end=24,
             fromHour=0,toHour=24,interval=60,studyCap=20,auto=False,sources=[],roamLimit=20)
BV=re.compile(r'BV[A-Za-z0-9]{10}')
class FixedHost(HTTPRedirectHandler):
    def redirect_request(self,*args):return None

HN_ITEM=re.compile(r'https://news\.ycombinator\.com/item\?id=([0-9]{1,16})')
NODE=re.compile(r'[a-zA-Z0-9_-]{1,60}')
FOLLOW_LABEL=rs.FOLLOW_LABEL

def public_feed(source,bv='',valid=lambda:True):
    if source in rs.forums.LABEL:return forum_feeds.feed(source,bv,valid)
    endpoints={'hn':'https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage=25',
        'v2':'https://www.v2ex.com/api/topics/hot.json',
        'bili':'https://api.bilibili.com/x/web-interface/popular?pn=1&ps=30'}
    if source=='bili' and BV.fullmatch(bv):
        endpoints[source]='https://api.bilibili.com/x/web-interface/archive/related?bvid='+bv
    author=''
    if source=='hn' and bv:
        if not re.fullmatch('hn:[0-9]{1,16}',bv):raise ValueError('原帖编号无效')
        item=pre.open_readers.data('https://hn.algolia.com/api/v1/items/'+bv[3:])
        author=item.get('author') or ''
        if (str(item.get('id'))!=bv[3:] or item.get('type')!='story' or
                not re.fullmatch('[a-zA-Z0-9_-]{1,40}',author)):
            raise ValueError('未取得原帖投稿人')
        endpoints[source]='https://hn.algolia.com/api/v1/search?tags=story,author_'+author+'&hitsPerPage=25'
    if source=='v2' and bv:
        if not bv.startswith('v2:') or not NODE.fullmatch(bv[3:]):raise ValueError('原帖板块无效')
        endpoints[source]='https://www.v2ex.com/api/topics/latest.json'
    if not valid():raise InterruptedError()
    req=Request(endpoints[source],headers={'User-Agent':'Mozilla/5.0 OneThread/1.0','Accept':'application/json'})
    with build_opener(FixedHost).open(req,timeout=12) as response:
        data=json.loads(response.read(2_000_000))
    if source=='bili':
        if data.get('code')!=0:raise RuntimeError('平台暂不可用')
        data=data['data'] if bv else data['data']['list']
    if source=='hn':data=data['hits']
    return feed_items(source,bv,data,author)

def feed_items(source,bv,data,author=''):
    items=[]
    for x in data[:30]:
        i=str(x.get('bvid') or x.get('objectID') or x.get('id') or '')
        if source=='bili' and not BV.fullmatch(i) or source!='bili' and not i.isdecimal():continue
        url={'bili':'https://www.bilibili.com/video/','hn':'https://news.ycombinator.com/item?id=','v2':'https://www.v2ex.com/t/'}[source]+i
        if author and (x.get('author')!=author or i==bv[3:]):continue
        node=(x.get('node') or {}).get('name','') if source=='v2' else ''
        if not NODE.fullmatch(node):node=''
        if source=='v2' and bv and node!=bv[3:]:continue
        title=clean(x.get('title'),180)
        if not title:continue
        text=x.get('desc') or x.get('story_text') or x.get('content') or ''
        items.append(dict(id=fp('feed',url),source={'bili':'B 站','hn':'Hacker News','v2':'V2EX'}[source],title=title,
            author=clean((x.get('owner') or {}).get('name') or x.get('author') or (x.get('member') or {}).get('username'),70),
            quote=clean(html.unescape(re.sub('<[^>]*>',' ',text)),600),url=url,bv=i if source=='bili' else '',fromBV=bv if source=='bili' else '',node=node))
    return items

class Channels:
    def __init__(self,owner):
        self.owner=owner
        self.e=e=owner.engine
        with model.ledger() as c:
            item=c.execute('select value from channels where id=1').fetchone()
        self.cfg={**DEFAULT,**(json.loads(item[0]) if item else {})}
        self.e.parallel_limit=self.cfg['parallel']
        with e.con() as c:
            c.execute('create table if not exists roam(id text primary key, at integer, body text)')
            state=c.execute("select v from settings where k='feed-state'").fetchone()
        self.state=json.loads(state[0]) if state else dict(cursor=0,after=0,related=[],message='还没有采集记录')
        self.occupied=set()
        self.pool=ThreadPoolExecutor(len(rs.SITES),thread_name_prefix='discovery')
        recovered=rs.recover(self.state)
        rs.configure(self.state,self.cfg)
        if recovered or self.cfg['sources']:self.save()
        self._allowed=False
        self.epoch=self.trace_epoch=self.feed_epoch=0
        self.checking=self.trace_note=''
        self.trace_wake=threading.Event()
        self.reviewer=threading.Thread(target=self.review_loop,daemon=True,name='discovery-preflight')
        self.wake=threading.Event()
        self.worker=threading.Thread(target=self.loop,daemon=True,name='public-discovery')

    def save(self,records=()):
        with self.e.con() as c:
            c.executemany('insert or replace into roam values(?,?,?)',[(x['id'],x['at'],json.dumps(x,ensure_ascii=False)) for x in records])
            c.execute("insert or replace into settings values('feed-state',?)",(json.dumps(self.state),))

    def recent(self,n=80):
        with self.e.con() as c:
            return [json.loads(x[0]) for x in c.execute('select body from roam order by at desc,rowid desc limit ?',(n,))]

    def upstream(self,events):
        """Resolve only missing ancestors, not old articles or review bodies, for the trail canvas."""
        seeds=[j['front'][0]['roamOrigin'] for j in self.e.jobs.values()
               if j.get('front') and j['front'][0].get('roamOrigin') and j['front'][0]['status']!='ignored']
        seen={v['id'] for v in events+seeds}
        pending={v['parentRoam'] for v in events+seeds if v.get('parentRoam')}-seen
        if not pending:return []
        result=[]
        with self.e.con() as c:
            while pending:
                batch=sorted(pending)[:200]
                seen.update(batch)
                pending.difference_update(batch)
                marks=','.join('?' for _ in batch)
                for raw, in c.execute(f'select body from roam where id in ({marks}) order by id',batch):
                    v=json.loads(raw)
                    if v.get('private') or v.get('source') not in pre.FEEDS:continue
                    result.append({k:v[k] for k in ('id','source','title','at','job','parentRoute','parentRoam') if k in v})
                    if v.get('parentRoam') and v['parentRoam'] not in seen:pending.add(v['parentRoam'])
        return result

    def news_head(self):
        with self.e.con() as c:
            return c.execute('select coalesce(max(rowid),0) from roam').fetchone()[0]

    def news_page(self,d):
        # A session cursor follows inserts and replacements, including same-second discoveries.
        # Frozen upper bound keeps a busy feed from blocking the first complete render.
        since,start,high=(d.get(k) for k in ('since','cursor','head'))
        if (type(since)!=int or not 0<=since<=32503680000 or
                type(start)!=int or type(high)!=int or not 0<=start<=high<=9007199254740991):
            raise ValueError('请重新打开今日动态')
        coverage=self.e.reader.journal.coverage(d.get('opened')) if d.get('coverage') is True else None
        with self.e.con() as c:
            rows=c.execute("""select rowid,id,at,body from roam
                where rowid>? and rowid<=? and at>=? order by rowid limit 201""",
                (start,high,since)).fetchall()
        events=[]
        for _,key,at,raw in rows[:200]:
            event=json.loads(raw)
            if event.get('source') not in pre.FEEDS or event.get('private'):continue
            events.append(dict(id=key,at=at,title=str(event.get('title') or '')[:260],
                               reason=str(event.get('reason') or event.get('question') or '')[:360]))
        return dict(events=events,cursor=rows[199][0] if len(rows)>200 else high,coverage=coverage)

    def message(self,w):
        if self.cfg['roamPaused']:return '已暂停' if self.cfg['sources'] else '未开启 · 请选择公开来源'
        if self.owner.paused:return '后台已全局暂停'
        if not self.allowed:return '等待研究与模型权限'
        if hasattr(self.owner,'waiting') and (reason:=self.owner.waiting()):return reason
        if w['roamStopped']:return '等待巡游时段'
        if not w['roamLeft']:return '巡游次数已用完，次日恢复'
        active=[s for k,s in self.state['workers'].items() if k in self.cfg['sources'] and s['status'] not in ('ended','paused')]
        if not active:return '所有巡游会话都已暂停或结束'
        running=[rs.SITES[s['source']][1] for s in active if s['status'] in ('reading','screening')]
        if running:return '正在巡游 · '+'、'.join(running)
        return self.state['message']

    def view(self,w):
        sessions=[dict(self.state['workers'][k],label=rs.SITES[k][1],finishing=k in self.occupied)
                  for k in self.cfg['sources']]
        usage=model.work_usage({s['session'] for s in sessions})
        for s in sessions:
            s['usage']=usage.get(s['session'],{})
            s['history']=list(s['history'])
            s['pendingFeeds']=[dict(key=k,label=FOLLOW_LABEL[s['source']],**self.state.get('parents',{}).get(k,{}))
                               for k in rs.queue(self.state,s['source'])]
        events=self.recent()
        try:feed_mode=bili_profiles.LABELS[bili_profiles.resolve(True)[0][2]]
        except Exception:feed_mode='未确认'
        return dict(self.cfg,forums=rs.forums.LABEL,biliAccess=feed_mode,sessions=sessions,checking=self.checking,traceNote=self.trace_note,message=self.message(w),events=events,upstream=self.upstream(events),newsHead=self.news_head(),after=self.state['after'],
            traceWait='寻迹已暂停' if self.cfg['tracePaused'] else '等待寻迹时段' if w['traceStopped'] else '今日寻迹次数已用完' if not w['remaining'] else '等待可用共享次数' if not w['shared'] else '')

    def command(self,d):
        e=self.e
        if d.get('version')!=self.cfg['version']:raise ValueError('设置已更新，请重新打开')
        cfg=self.cfg.copy()
        action=d.get('action')
        if action=='session':
            from copy import deepcopy
            before=self.state['workers']
            self.state['workers']=deepcopy(before)
            try:
                rs.control(self.state,cfg,d)
                self.save()
            except Exception:
                self.state['workers']=before
                raise
            self.wake.set()
            return
        if action=='handoff':
            x=self.record(d.get('event'))
            if not x or x.get('job'):raise ValueError('线索已经移交或记录已更新')
            if d.get('expected') is not None and d['expected']!=self.event_state(x):raise ValueError('线索已更新，请重新打开')
            request=self.event_state(x)=='suggest'
            x.update(pending=request,manual=request)
            x.pop('approved',None)
            if not request:x['review']=dict(at=now(),decision='cancelled',reason='你已取消本次移交。')
            self.save([x])
        elif action=='related':
            source=d.get('source','bili')
            if source not in cfg['sources']:raise ValueError('请先在巡游设置中授权对应的公开来源')
            bv=d.get('bv','')
            if source=='bili' and not BV.fullmatch(bv):raise ValueError('无效视频编号')
            token,parent,_=self.follow_origin(d,source,bv)
            if source=='bili':parent['feedRevision']=bili_profiles.resolve(True)[0][1]
            pending=rs.queue(self.state,source)
            if token in pending:raise ValueError('该方向已在等待巡游，保留原来的起点')
            if len(pending)>=40:raise ValueError('该来源已有 40 条待巡游请求，请先处理或取消')
            pending.append(token)
            self.state.setdefault('parents',{})[token]=parent
            self.save()
        elif action=='cancel-related':
            source=d.get('source');token=d.get('key')
            if source not in cfg['sources'] or token not in rs.queue(self.state,source):raise ValueError('请求已处理或已变化')
            pending=rs.queue(self.state,source)
            if pending[0]==token and source in self.occupied:raise ValueError('此来源正在处理，请先暂停会话再取消')
            pending.remove(token)
            self.state.get('parents',{}).pop(token,None)
            self.save()
        elif action=='toggle':
            if d.get('lane') not in ('trace','roam'):raise ValueError('未知通道')
            k=d['lane']+'Paused';cfg[k]=not cfg[k]
        elif action=='conditions':
            import desktop_conditions
            desktop_conditions.configure(cfg,d)
        elif action=='set':
            cap=d.get('studyCap',cfg['studyCap'])
            if type(cap)!=int or not 1<=cap<=100000:raise ValueError('新课题次数应在 1 至 100000 之间')
            cfg['studyCap']=cap
            rs.options(cfg,d)
            for k,low,high in [('limit',1,100000),('roamLimit',1,100000),('parallel',1,3),('interval',1,1440),
                               ('start',0,23),('end',0,24),('fromHour',0,23),('toHour',0,24)]:
                if type(d.get(k))!=int or not low<=d[k]<=high:raise ValueError(f'{k} 应在 {low} 至 {high} 之间')
                if k!='limit':cfg[k]=d[k]
            if not isinstance(d.get('sources'),list) or not all(isinstance(s,str) and s in rs.SITES for s in d['sources']):raise ValueError('请使用支持的公开来源')
            cfg.update(sources=list(dict.fromkeys(d['sources'])),auto=d.get('auto') is True,roamPaused=d.get('roamPaused') is not False)
        else:raise ValueError('未知操作')
        if not cfg['roamPaused'] and not cfg['sources']:raise ValueError('请先选择巡游来源')
        if not cfg['roamPaused'] and (action=='set' or d.get('lane')=='roam') and not self.allowed:raise ValueError('请先允许自动研究和模型调用')
        cfg['version']+=1
        with model.ledger() as c:
            c.execute('insert or replace into channels values(1,?)',(json.dumps(cfg),))
            if action=='set':
                c.execute('insert or replace into allocation values(1,?,?)',(e.prefs.get('studyReserve',0),d['limit']))
        if action=='set':
            from frontier import choices
            e.prefs=choices(dict(e.prefs,limit=d['limit']))
            e.profile()
            for j in e.jobs.values():
                j['cfg']['limit']=d['limit']
                if j['status']=='quota' and model.budget(d['limit'])['remaining']:j.update(status='running',delay=0)
                e.save(j)
        e.parallel_limit=cfg['parallel']
        self.cfg=cfg
        if action=='set':
            rs.configure(self.state,cfg)
            self.save()
        if action in ('set','conditions'):self.invalidate()
        elif action=='toggle' and d.get('lane')=='trace':self.trace_epoch+=1
        elif action=='toggle':self.feed_epoch+=1
        self.wake.set();self.trace_wake.set()

    def event_state(self,x):
        if self.checking==x['id']:return 'checking'
        return 'pending' if x.get('pending') else 'suggest'

    def follow_origin(self,d,source,bv=''):
        """Resolve an identifier from a saved record, never a client-supplied URL."""
        site,label=rs.SITES[source]
        event=d.get('event')
        if source=='bili' and not event and not d.get('originJob'):
            # Older clients only sent a BV identifier.
            with self.e.con() as c:
                row=c.execute("select id from roam where json_extract(body,'$.bv')=? limit 1",(bv,)).fetchone()
            if row:event=row[0]
        if event:
            x=self.record(event)
            if x and not x.get('private') and x.get('source')==label:
                key=self.follow_key(source,x,bv)
                if key:return key,dict(parentRoam=event),pre.observation(x)
        else:
            j=self.e.jobs.get(d.get('originJob'))
            if j and site in pre.research_space.allowed(self.e,j):
                b=next((r for r in j['front'] if r['id']==d.get('originRoute') and r['status']!='ignored'),None)
                if b:
                    for ref in (b.get('newRef'),b.get('ref'),b.get('roamOrigin')):
                        if not ref or ref.get('private') or ref.get('source') not in (site,label):continue
                        key=self.follow_key(source,ref,bv)
                        if not key:continue
                        prior=pre.observation(ref)
                        if not j.get('private') and not j['cfg'].get('group') and pre.research_space.safe(b,{site}):
                            if ref is not b.get('roamOrigin'):
                                prior.update(pre.observation(dict(reason=b.get('why'),question=b['label'])))
                            prior.update(pre.observation(dict(lastSearch=query(b['q']))))
                        stamp=fp(j.get('studyInstance'),j.get('goalId'),j['topic'],b['q'],ref.get('url'),prior)
                        return key,dict(parentRoute=j['id']+'|'+b['id'],originStamp=stamp),prior
        raise ValueError('没有可核对的公开起点')

    @staticmethod
    def follow_key(source,ref,bv):
        if source in rs.forums.LABEL:return rs.forums.follow_key(source,ref)
        if source=='v2' and NODE.fullmatch(ref.get('node','')):return 'v2:'+ref['node']
        if source=='hn' and (m:=HN_ITEM.fullmatch(ref.get('url',''))):return 'hn:'+m[1]
        if source=='bili':
            import bili_origin
            try:url=bili_origin.destination(ref.get('url'))
            except ValueError:return
            if url.startswith('https://www.bilibili.com/video/'+bv+'/'):return bv

    def parent_context(self,source,key,parent):
        if not key:return {}
        if parent.get('parentRoute'):
            job,sep,route=parent['parentRoute'].partition('|')
            if not sep:return
            origin=dict(originJob=job,originRoute=route)
        elif parent.get('parentRoam'):origin=dict(event=parent['parentRoam'])
        else:return
        try:
            current,expected,observation=self.follow_origin(origin,source,key if source=='bili' else '')
        except ValueError:return
        # Legacy pending records predate revision checks. Recheck the saved URL and scope only.
        if 'originStamp' not in parent:expected.pop('originStamp',None)
        if source=='bili':
            revision=bili_profiles.resolve(True)[0][1]
            if 'feedRevision' in parent:expected['feedRevision']=revision
            elif revision:return
        if current==key and expected==parent:return observation

    def invalidate(self):
        self.epoch+=1
        self.trace_wake.set();self.wake.set()

    @property
    def allowed(self):return self._allowed

    @allowed.setter
    def allowed(self,value):
        if self._allowed!=value:
            self._allowed=value
            self.invalidate()

    def record(self,key):
        if not isinstance(key,str):return None
        with self.e.con() as c:row=c.execute('select body from roam where id=?',(key,)).fetchone()
        return json.loads(row[0]) if row else None

    def review_loop(self):
        while not self.e.exit.is_set():
            try:self.deliver()
            except Exception as ex:
                with self.e.lock:
                    self.trace_note='移交未完成 · '+type(ex).__name__
            self.trace_wake.wait(12);self.trace_wake.clear()

    def next_event(self,link_only=False):
        topics={canonical(j['topic']) for j in self.e.jobs.values()} if link_only else set()
        with self.e.con() as c:
            for row in c.execute("""select body from roam where json_extract(body,'$.pending')=1
                order by coalesce(json_extract(body,'$.manual'),0) desc,at,rowid"""):
                x=json.loads(row[0])
                if x.get('job'):continue
                if x.get('manual') or self.cfg['auto'] and pre.FEEDS.get(x['source'],('',))[0] in self.cfg['sources']:
                    if link_only:
                        question=x['review']['question'] if x.get('approved') else x['question']
                        if 'roam_'+x['id'] not in self.e.jobs and canonical(question) not in topics:continue
                    return x

    def ready(self):
        return self.allowed and self.owner.alive() and self.e.prefs.get('ai') and not self.e.exit.is_set()

    def transfer(self,x,review):
        """Commit the capped study first. Its deterministic ID recovers an interrupted link."""
        e=self.e
        question=review.get('question') or x['question']
        jid='roam_'+x['id']
        job=None
        if review['decision']=='link':
            job=e.jobs.get(review['job'])
            if not job:review.update(decision='defer',reason='旧课题已移除，请重新确认。')
        elif review['decision'] in ('open','manual'):
            candidate=e.jobs.get(jid)
            if candidate:
                if any((r.get('roamOrigin') or {}).get('id')==x['id'] for r in candidate['front']):
                    job=candidate
                    review['calls']=job.get('studyPolicy',{}).get('calls')
                else:
                    review.update(decision='defer',reason='原研究已变化，请重新核对移交目标。')
            else:
                job=next((j for j in e.jobs.values() if canonical(j['topic'])==canonical(question)),None)
                if job:review.update(decision='link',reason='已有相同研究目标，只关联原记录，保留运行状态。',job=job['id'])
        if not job and review['decision'] in ('open','manual'):
            review['calls']=self.cfg['studyCap']
            origin=pre.handoff_origin(x,review)
            handoff=dict(cap=review['calls'],origin=origin,why=review.get('reason') or x['reason'])
            job=e.launch(jid,question,e.prefs,False,focus=review.get('query') or x['query'],auto=True,handoff=handoff)
        if job:x['job']=job['id']
        x.pop('approved',None)
        x.update(pending=False,review=review)
        self.save([x])

    def deliver(self):
        e=self.e
        with e.lock:
            if not self.ready():return
            self.trace_note=''
            limit=e.prefs.get('limit',500)
            budget=model.budget(limit)
            if budget['traceStopped'] or self.cfg['tracePaused']:return
            can_start=model.available(budget,'background')
            x=self.next_event()
            if not x:return
            if not can_start:
                self.trace_note='等待可用寻迹次数'
                x=self.next_event(link_only=True)
                if not x:return
            if x.get('approved') and x.get('review',{}).get('decision')=='open':
                self.transfer(x,x['review'])
                return
            if x.get('manual') or 'roam_'+x['id'] in e.jobs or any(canonical(j['topic'])==canonical(x['question']) for j in e.jobs.values()):
                self.transfer(x,dict(decision='manual',at=now(),reason=x['reason']))
                return
            epoch=(self.epoch,self.trace_epoch)
            sites=set(e.prefs.get('sites',())) & pre.research_space.PUBLIC - {'qq'}
            self.trace_note='主管预查 · '+x['question']
            def valid():
                return (epoch==(self.epoch,self.trace_epoch) and self.ready() and self.cfg['auto'] and not self.cfg['tracePaused']
                        and sites==set(e.prefs.get('sites',())) & pre.research_space.PUBLIC - {'qq'}
                        and self.record(x['id'])==x)
        # Long reads and inference must not monopolize the engine lock or the feed worker.
        payload,hits=pre.prepare(e,x,sites)
        with e.models:
            with e.lock:
                if not valid() or not model.available(model.budget(limit),'background'):return
                # Persist a non-retryable checkpoint before a potentially billable call.
                x.update(pending=False,review=dict(at=now(),decision='interrupted',reason='预查未完成，已保留建议，未自动重试。'))
                self.save([x])
                self.checking=x['id']
            try:
                with model.charging('background'),model.working('preflight:'+x['id']):
                    result=model.run('study_lead',payload,limit)
            finally:
                with e.lock:self.checking='';self.trace_note=''
        with e.lock:
            if not valid():return
            review=pre.review(result,payload,hits)
            if review['decision']=='link':
                job=e.jobs.get(review['job'])
                if not job or not any(b['id']==review['route'] for b in job['front'] if b['status']!='ignored'):
                    review['route']=''
            if review['decision']=='open':
                # The paid review survives a restart between job creation and the link commit.
                x.update(pending=True,review=review,approved=True)
                self.save([x])
                if not model.available(model.budget(limit),'background'):return
            self.transfer(x,review)

    def cycle(self,wait=True):
        e=self.e
        with e.lock:
            if not self.ready():return
            cfg=self.cfg
            if cfg['roamPaused'] or not cfg['sources'] or self.state['after']>now():return
            limit=e.prefs.get('limit',500)
            w=model.budget(limit)
            if not model.available(w,'roam'):return
            generation=(self.epoch,self.feed_epoch)
            batch=rs.claim(self.state,cfg,self.occupied,w['roamLeft'])
            if not batch:return
            self.save()
            self.occupied.update(t[0] for t in batch)
            futures=[self.pool.submit(self._read,t,generation,limit) for t in batch]
        if wait:
            for f in futures:f.result()

    def _read(self,task,generation,limit):
        e=self.e
        source,token,rev,bv,parent=task
        site=rs.SITES[source][0]
        action=FOLLOW_LABEL[source] if bv else '巡游推荐'

        def current():
            s=self.state['workers'][source]
            return s if s['session']==token and s['revision']==rev else None

        prior={}
        stamp=None
        access='公开'
        def valid():
            nonlocal prior
            active=(current() is not None and generation==(self.epoch,self.feed_epoch) and self.ready()
                    and source in self.cfg['sources'] and not self.cfg['roamPaused'])
            if active and stamp and not bili_profiles.current(stamp,True):return False
            if active:prior=self.parent_context(source,bv,parent)
            if active and prior is None:
                finish('done','起点或授权已变化，已取消该次定向巡游')
                return False
            return active

        def finish(status,message,selected=(),**extra):
            s=current()
            if s is None:return
            if status=='done':
                s['found']+=len(selected)
                if bv and rs.queue(self.state,source)[:1]==[bv]:
                    rs.queue(self.state,source).pop(0)
                    self.state.get('parents',{}).pop(bv,None)
            rs.note(s,status,message,**extra)
            self.state['message']=rs.SITES[source][1]+' · '+message
            self.save(selected)

        try:
            auth=None
            if source=='bili':
                stamp,auth=bili_profiles.resolve(True)
                access=bili_profiles.LABELS[stamp[2]]
                if auth and not bv:action='账号首页'
            with e.lock:
                if not valid():return
            def check_access():
                with e.lock:return valid()
            try:
                if auth:pool=feed_items(source,bv,bili_profiles.feed(auth,bv,check_access))
                else:pool=public_feed(source,bv,check_access) if bv and (source=='hn' or source in rs.forums.LABEL) else public_feed(source,bv)
            except Exception as err:
                e.reader.journal.record(site,action,access,errors=[str(err)],interrupted=isinstance(err,InterruptedError))
                raise
            e.reader.journal.record(site,action,access,len(pool))
            with e.lock:
                if not valid():return
                with e.con() as c:
                    pool=[v for v in pool if not c.execute('select 1 from roam where id=?',(v['id'],)).fetchone()]
                    history=[json.loads(row[0])['question'] for row in c.execute(
                        "select body from roam where json_extract(body,'$.session')=? order by at desc,rowid desc limit 6",(token,))]
                if not pool:
                    finish('done','本轮没有新条目')
                    return
                if not model.available(model.budget(limit),'roam'):
                    finish('idle','等待巡游额度或运行时段')
                    return
                s=current()
                s['angle']=rs.angle(self.state,self.cfg)
                data=dict(publicFeed=[dict(index=i,title=v['title'],description=v['quote'],author=v['author']) for i,v in enumerate(pool)],
                          previous=[r['question'] for r in self.recent(20) if r.get('session')!=token
                                    and pre.FEEDS.get(r['source'],('',))[0] in self.cfg['sources']],
                          sessionHistory=history,focus=rs.ANGLES[s['angle']],interests=str(e.interest)[:1200])
                if prior:data['priorObservation']=prior
                rs.note(s,'screening','正在筛选 '+str(len(pool))+' 条推荐',angle=s['angle'])
                self.save()
            with model.charging('roam'),model.working(token):
                result=model.run('scout',data,limit)
            with e.lock:
                if not valid():return
                if 'error' in result:
                    finish('failed','模型未能完成筛选 · '+str(result['error'])[:80])
                    return
                selected={}
                for r in result['value']['discoveries']:
                    if not isinstance(r,dict) or type(r.get('index'))!=int or not 0<=r['index']<len(pool):continue
                    question=query(r.get('question'));q=query(r.get('query'))
                    if not question or not q:continue
                    v=pool[r['index']]
                    if self.record(v['id']):continue
                    selected[v['id']]=dict(v,question=question,query=q,reason=clean(r.get('reason'),360),at=now(),
                                           pending=self.cfg['auto'],session=token,angle=s['angle'],via=action,access=access,
                                           **{k:v for k,v in parent.items() if k in ('parentRoute','parentRoam')})
                    if len(selected)==3:break
                finish('done',f'筛选 {len(pool)} 条，发现 {len(selected)} 个方向',list(selected.values()),events=list(selected))
                if selected:self.trace_wake.set()
        except Exception as ex:
            with e.lock:
                if isinstance(ex,bili_profiles.Failure):
                    message={'AUTH_REQUIRED':'登录失效，请在平台账号重新扫码','UNAVAILABLE':'账号首页未提供可读的视频卡片',
                             'RATE_LIMITED':'平台限流，请稍后重试'}.get(str(ex),'无法读取账号推荐，请检查网络和登录')
                    if valid():finish('failed',message+'，未切换为访客')
                elif isinstance(ex,pre.open_readers.ReadError) and valid():finish('failed',str(ex)[:90])
                elif valid():finish('failed','暂未完成 · '+type(ex).__name__+'，下轮再试')
        finally:
            with e.lock:
                self.occupied.discard(source)
                s=current()
                if s and s['status'] in ('reading','screening'):
                    finish('idle','本轮已停止，迟到的结果不会写入')
                self.wake.set()

    def loop(self):
        while not self.e.exit.is_set():
            try:self.cycle(wait=False)
            except Exception as ex:
                with self.e.lock:
                    self.state.update(after=now()+60*self.cfg['interval'],message='暂未完成 · '+type(ex).__name__+'，稍后重试')
            self.wake.wait(12);self.wake.clear()
