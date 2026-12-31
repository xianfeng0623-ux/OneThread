"""Public fixture only. Exercise real counters, persisted handoffs and pause races offline."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
import channels
import threading
import roam_sessions as rs
import model_bridge as model
import roam_preflight as pre
from frontier import Frontier,choices
from test_collaboration import seed

real_public_feed=channels.public_feed

def example(i=0):
    return dict(id='event'+str(i),at=i+1,title='观察站记录',source='Hacker News',author='甲',
                quote='林冠高度在干旱之后出现变化',question='怎样用无人机调查干旱影响',query='林冠高度',
                reason='与旧记录有出入',url='https://news.ycombinator.com/item?id=122',pending=True)

class Handoffs(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        def stub(target,name,**opts):
            p=patch.object(target,name,**opts)
            self.addCleanup(p.stop)
            return p.start()
        stub(model,'LEDGER',new=self.root/'ledger.sqlite')
        stub(channels.bili_profiles.store,'FILE',new=self.root/'accounts.dpapi')
        self.feed=stub(channels,'public_feed',return_value=[])
        self.read=stub(pre.open_readers,'data',return_value=dict(text='记录显示叶面积下降',children=[dict(text='<p>测量误差不可忽视</p>',id='5')]))
        self.run=stub(model,'run',side_effect=self.review)
        self.e=Frontier(self.root)
        self.addCleanup(self.e.close)
        self.e.prefs=choices(dict(ai=True,sites=['bilibili','hackernews'],limit=50))
        self.old=seed(self.e)
        self.old.update(status='paused')
        self.owner=SimpleNamespace(engine=self.e,alive=lambda:True,paused=False)
        self.c=channels.Channels(self.owner)
        self.addCleanup(self.c.pool.shutdown)
        self.c.allowed=True
        self.configure()
        self.c.save([example()])
        self.response=dict(decision='open',question='干旱怎样改变冠层面积',query='无人机 冠层面积 干旱',
                           reason='需要分辨传感器偏差',gain='核对叶面积随时间的变化',citation='测量误差不可忽视')

    def test_today_catches_up_at_equal_times_and_refreshes_by_id(self):
        from research_api import Research
        owner=SimpleNamespace(engine=self.e,channels=self.c)
        self.c.save([dict(example(i),at=12345) for i in range(1,416)]+
                    [dict(example(416),at=12345,private=True),dict(example(417),at=12345,source='qq')])
        def page(start,head):
            return Research.handle(owner,dict(op='today-page',window='news',cursor=start,head=head,
                                              since=12000,opened=12000,coverage=start==0))
        head=self.c.news_head()
        batch=page(0,head)
        self.assertEqual(len(batch['events']),200)
        self.assertEqual(set(batch['events'][0]),{'id','at','title','reason'})
        self.assertTrue(batch['coverage']['limited'])
        items={event['id'] for event in batch['events']}
        self.c.save([dict(example(418),at=12345)])
        while batch['cursor']<head:
            batch=page(batch['cursor'],head)
            self.assertIsNone(batch['coverage'])
            items.update(e['id'] for e in batch['events'])
        self.assertEqual(items,{'event'+str(i) for i in range(1,416)})
        self.c.save([dict(example(1),at=12345,reason='补充')])
        update=page(head,self.c.news_head())
        self.assertEqual([r['id'] for r in update['events']],['event418','event1'])
        self.assertEqual(update['events'][1]['reason'],'补充')
        self.assertFalse(self.feed.called)
        self.assertFalse(self.run.called)
        for start in [-2,head+1,True,0.1]:
            with self.assertRaises(ValueError):page(start,head)

    def test_runtime_conditions_persist_independently(self):
        before=self.c.cfg.copy()
        self.c.command(dict(version=before['version'],action='conditions',idleMinutes=15,keepWorking=False))
        after=channels.Channels(self.owner).cfg
        self.assertEqual(after,{**before,'version':before['version']+1,'idleMinutes':15,'keepWorking':False})
        with self.assertRaises(ValueError):
            self.c.command(dict(version=before['version'],action='conditions',idleMinutes=0,keepWorking=True))
        self.assertEqual(self.old['status'],'paused')
        self.run.assert_not_called()

    def configure(self,**kw):
        self.c.command({**self.c.cfg,'action':'set','limit':50,'sources':['hn','bili'],'auto':True,
                        'roamPaused':False,'studyCap':7,**kw})

    def review(self,kind,data,limit):
        self.assertEqual(kind,'study_lead')
        self.assertEqual(model._lane.get(),'background')
        self.assertIn('立题',model.instructions(kind,data))
        self.assertTrue(model.reserve(kind,limit)[1])
        self.payload=data
        return dict(value=self.response)

    def current(self):return self.c.record('event0')

    def test_open_dedup_and_cap_on_disk(self):
        self.c.deliver()
        self.assertTrue(any('林冠' in v['name'] for v in self.payload['history']))
        self.assertEqual(self.current()['review']['decision'],'open')
        j=self.e.jobs[self.current()['job']]
        self.assertTrue(j['auto'])
        self.assertEqual(j['studyPolicy']['calls'],7)
        self.assertEqual(j['front'][0]['roamOrigin']['title'],'观察站记录')
        self.assertEqual(j['front'][0]['q'],self.response['query'])
        self.c.deliver()
        self.run.assert_called_once()
        clone=Frontier(self.root)
        self.addCleanup(clone.close)
        self.assertEqual(clone.jobs[j['id']]['studyPolicy']['calls'],7)
        self.assertEqual(model.budget(50)['used'],1)
        self.assertEqual(model.budget(50)['roamUsed'],0)

    def test_round_trip_keeps_matched_comment_and_gap(self):
        self.configure(sources=['hn'])
        self.c.deliver()
        j=self.e.jobs[self.current()['job']]
        seed=j['front'][0]
        seed['status']='running'
        self.run.side_effect=None
        self.run.return_value=dict(value=dict(selected=[]))
        self.e.ask(j,seed,'select_hits',dict(topic=j['topic'],items=[]))
        data=self.run.call_args.args[1]
        prior=data['priorObservation']
        self.assertEqual((prior['kind'],prior['ref'],prior['citation']),('评论','5',self.response['citation']))
        self.assertEqual(prior['question'],example()['question'])
        self.assertEqual(prior['gain'],self.response['gain'])
        self.assertNotIn('passages',prior)
        self.assertIn('独立证据',model.instructions('select_hits',data))
        child=self.e.add(j,'林冠变化','林冠变化',seed['id'],'追查原因')
        child['status']='running'
        self.e.ask(j,child,'select_hits',dict(topic=j['topic'],items=[]))
        self.assertEqual(self.run.call_args.args[1]['priorObservation'],prior)
        self.e.ask(j,child,'audit',dict(claims=[],sources=[]))
        self.assertNotIn('priorObservation',self.run.call_args.args[1])
        self.e.prefs['sites']=['bilibili']
        self.e.ask(j,seed,'select_hits',dict(topic=j['topic'],items=[]))
        self.assertNotIn('priorObservation',self.run.call_args.args[1])
        self.e.prefs['sites']=['hackernews']
        j.update(status='paused',private=[dict(text='不相关私人资料')])
        self.c.command(dict(action='related',source='hn',originJob=j['id'],originRoute=seed['id'],version=self.c.cfg['version']))
        self.run.side_effect=self.scout
        self.feed.return_value=[dict(example(2),url='https://news.ycombinator.com/item?id=125')]
        self.c.cycle()
        data=self.run.call_args.args[1]
        self.assertEqual(data['priorObservation'],prior)
        self.assertNotIn('不相关私人资料',str(data))
        self.assertEqual(self.c.record('event2')['parentRoute'],j['id']+'|'+seed['id'])
        self.assertEqual(j['status'],'paused')
        self.assertEqual(model.budget(50)['roamUsed'],1)

    def test_trail_outlives_recent_feed_without_copying_all_old_reviews(self):
        self.c.save([dict(example(),parentRoam='first'),
                     dict(example(),id='first',parentRoam='older',review={'passages':['unused']}),
                     dict(example(),id='older',parentRoam='first')])
        self.c.deliver()
        self.c.save([dict(example(i),pending=False) for i in range(1,101)])
        view=self.c.view(model.budget(50))
        self.assertEqual(len(view['events']),80)
        self.assertEqual([r['id'] for r in view['upstream']],['first','older'])
        self.assertNotIn('review',view['upstream'][0])
        self.assertNotIn('quote',view['upstream'][0])

    def test_restart_after_study_commit_uses_saved_review_once(self):
        save=self.c.save
        def interrupted(records=()):
            if records and records[0].get('job'):raise OSError('simulated interruption')
            save(records)
        with patch.object(self.c,'save',side_effect=interrupted),self.assertRaises(OSError):
            self.c.deliver()
        self.assertTrue(self.current()['approved'])
        j=self.e.jobs['roam_event0']
        j['status']='paused'
        self.configure(limit=1)
        other=channels.Channels(self.owner)
        self.addCleanup(other.pool.shutdown)
        other.allowed=True
        other.deliver()
        self.assertEqual(self.current()['job'],j['id'])
        self.assertEqual(self.current()['review']['citation'],self.response['citation'])
        self.assertEqual(j['status'],'paused')
        self.run.assert_called_once()

    def test_free_link_behind_waiting_event_with_no_budget(self):
        self.configure(limit=1)
        self.assertTrue(model.reserve('study_lead',1)[1])
        self.c.save([dict(example(2),question=self.old['topic'])])
        self.c.deliver()
        self.assertTrue(self.current()['pending'])
        self.assertEqual(self.c.record('event2')['job'],self.old['id'])
        self.assertEqual(self.old['status'],'paused')
        self.read.assert_not_called()
        self.run.assert_not_called()

    def test_edited_direction_invalidates_queued_return(self):
        self.configure(sources=['bili'])
        b=self.old['front'][-1]
        bv='BV11A22b33c4'
        d=dict(action='related',version=self.c.cfg['version'],bv=bv,originJob='forest',originRoute=b['id'])
        b['ref']['url']='https://example.invalid/?v='+bv
        with self.assertRaises(ValueError):self.c.command(d)
        b['ref']['url']='https://www.bilibili.com/video/'+bv
        self.c.command(d)
        self.old['topic']='已改变的问题'
        self.c.cycle()
        self.feed.assert_not_called()
        self.run.assert_not_called()
        self.assertFalse(rs.queue(self.c.state,'bili'))

    def test_pause_and_last_call_do_not_double_charge(self):
        self.configure(limit=1)
        self.c.command(dict(version=self.c.cfg['version'],action='toggle',lane='trace'))
        self.c.deliver()
        self.read.assert_not_called()
        self.c.command(dict(version=self.c.cfg['version'],action='toggle',lane='trace'))
        self.c.deliver()
        self.assertTrue(self.current()['approved'])
        self.assertEqual(len(self.e.jobs),1)
        self.configure(limit=5)
        self.c.deliver()
        self.assertTrue(self.current()['job'])
        self.run.assert_called_once()

    def test_link_does_not_wake_old_study(self):
        self.response=dict(decision='link',previous=0,reason='此前已有相同的调查')
        self.c.deliver()
        self.assertEqual(self.current()['job'],self.old['id'])
        self.assertEqual(self.old['status'],'paused')

    def test_wrong_quote_and_fake_link_are_not_accepted(self):
        self.response['citation']='模型编造的内容'
        self.c.deliver()
        self.assertEqual(self.current()['review']['decision'],'defer')
        self.c.save([example(1)])
        self.response=dict(decision='link',previous=-1,reason='误认')
        self.c.deliver()
        self.assertEqual(self.c.record('event1')['review']['decision'],'defer')
        self.assertEqual(len(self.e.jobs),1)

    def test_old_suggestion_and_explicit_handoff_without_automatic_approval(self):
        self.configure(auto=False)
        self.c.save([dict(example(i),pending=False) for i in range(90)])
        self.assertFalse(any(v['id']=='event0' for v in self.c.recent()))
        self.c.deliver()
        self.c.command(dict(action='handoff',version=self.c.cfg['version'],event='event0',expected='suggest'))
        self.c.deliver()
        self.assertEqual(self.current()['review']['decision'],'manual')
        self.run.assert_not_called()
        self.assertEqual(model.budget(50)['used'],0)

    def test_cancel_during_review_and_reopen(self):
        def cancel(*args):
            self.c.command(dict(action='handoff',event='event0',version=self.c.cfg['version'],expected='checking'))
            return self.review(*args)
        self.run.side_effect=cancel
        self.c.deliver()
        self.assertEqual(self.current()['review']['decision'],'cancelled')
        self.assertEqual(len(self.e.jobs),1)
        other=channels.Channels(self.owner)
        other.allowed=True
        other.deliver()
        self.run.assert_called_once()

    def test_pause_resume_discards_late_result(self):
        def pause(*args):
            for _ in range(2):
                self.c.command(dict(action='toggle',lane='trace',version=self.c.cfg['version']))
            return self.review(*args)
        self.run.side_effect=pause
        self.c.deliver()
        self.assertEqual(len(self.e.jobs),1)
        self.assertEqual(self.current()['review']['decision'],'interrupted')

    def test_unauthorized_site_and_error_are_not_retried(self):
        self.e.prefs['sites']=['bilibili']
        self.run.side_effect=None
        self.run.return_value=dict(error='暂时不可用')
        for _ in range(2):self.c.deliver()
        self.read.assert_not_called()
        self.run.assert_called_once()
        self.assertEqual(self.current()['review']['decision'],'error')

    def test_return_to_roaming_and_revoke(self):
        b=self.old['front'][-1]
        bv='BV11A22b33c4'
        d=dict(action='related',version=self.c.cfg['version'],bv=bv,originJob='forest',originRoute=b['id'])
        with self.assertRaises(ValueError):self.c.command(d)
        b['ref']['url']='https://www.bilibili.com/video/'+bv
        self.c.command(d)
        self.c.state['cursor']=1
        self.feed.return_value=[dict(example(2),source='B 站',bv='BV22a33b44c5',fromBV=bv)]
        def decide(kind,data,limit):
            self.assertEqual(model._lane.get(),'roam')
            self.assertTrue(model.reserve(kind,limit)[1])
            return dict(value=dict(discoveries=[dict(example(),index=0)]))
        def revoked(*args):
            self.c.allowed=False
            return decide(*args)
        self.run.side_effect=revoked
        self.c.cycle()
        self.assertIsNone(self.c.record('event2'))
        self.assertEqual(self.c.state['related'],[bv])
        self.c.allowed=True
        self.run.side_effect=decide
        self.c.state.update(cursor=1,after=0)
        self.c.cycle()
        self.assertEqual(self.c.record('event2')['parentRoute'],'forest|'+b['id'])
        self.assertEqual(model.budget(50)['used'],0)
        self.assertEqual(model.budget(50)['roamUsed'],2)

    def session(self,source,operation):
        s=self.c.state['workers'][source]
        self.c.command(dict(action='session',operation=operation,source=source,
                            version=self.c.cfg['version'],session=s['session'],revision=s['revision']))

    def feeds(self,source,bv):
        return [dict(example(),id='item'+source,source=rs.SITES[source][1],title=source)]

    def scout(self,kind,data,limit):
        if kind!='scout' or not model._work_session.get().startswith('roam:'):
            raise AssertionError()
        if not model.reserve(kind,limit)[1]:raise AssertionError()
        return dict(value=dict(discoveries=[dict(example(),index=0)]))

    def test_forum_round_trip_and_revocation(self):
        self.configure(sources=['rust'])
        self.e.prefs['sites']=['rust']
        self.feed.side_effect=real_public_feed
        self.run.side_effect=self.scout
        topic=dict(id=11,title='Field measurement',category_id=8,post_stream=dict(posts=[
            dict(post_number=1,cooked='original'),dict(post_number=2,cooked='hidden',hidden=True),
            dict(post_number=3,cooked='<p>测量误差不可忽视</p>',username='Tester')]))
        other=dict(id=12,title='Next',category_id=8)
        self.read.side_effect=[
            dict(topic_list=dict(topics=[topic])),topic,topic,
            dict(topic_list=dict(topics=[topic,dict(other,id=99,category_id=9),other]))]
        self.c.cycle()
        start=self.c.recent()[0]
        self.assertEqual(start['source'],'Rust 论坛')
        self.run.side_effect=self.review
        self.c.deliver()
        job=self.e.jobs[self.c.record(start['id'])['job']]
        route=job['front'][0]
        o=route['roamOrigin']
        self.assertEqual(o['citationUrl'],'https://users.rust-lang.org/t/11/3')
        self.assertEqual(o['citationAuthor'],'Tester')
        self.assertNotIn('hidden',str(self.payload))
        self.c.command(dict(action='related',source='rust',originJob=job['id'],originRoute=route['id'],version=self.c.cfg['version']))
        self.c.state['after']=0
        self.run.side_effect=self.scout
        self.c.cycle()
        self.assertEqual(self.run.call_args.args[1]['priorObservation']['citation'],self.response['citation'])
        self.assertEqual(self.c.recent()[0]['parentRoute'],job['id']+'|'+route['id'])
        self.assertEqual(self.c.recent()[0]['title'],'Next')
        self.assertEqual(model.budget(50)['roamUsed'],2)
        self.assertEqual(model.budget(50)['used'],1)
        self.assertEqual([r['action'] for r in self.e.reader.journal.view()['rows']],['同一板块','立题预查','巡游推荐'])
        self.c.command(dict(action='related',source='rust',event=start['id'],version=self.c.cfg['version']))
        def stop(url):
            self.configure(sources=['hn'])
            return topic
        self.read.side_effect=stop
        self.c.state['after']=0
        self.c.cycle()
        self.assertEqual(self.read.call_count,5)
        self.assertEqual(model.budget(50)['roamUsed'],2)
        self.assertEqual(self.c.state['workers']['rust']['status'],'paused')
        self.assertEqual(self.old['status'],'paused')

    def test_opt_in_homepage_access_and_revocation(self):
        self.configure(sources=['bili'])
        profiles=channels.bili_profiles
        profiles.store.save(dict(biliMode='dedicated',biliFeed=True,
                                 biliProfiles=dict(dedicated=dict(sessdata='isolated-login'))))
        self.run.side_effect=self.scout
        first=dict(bvid='BV11A22b33c4',title='初次观察',owner=dict(name='测试投稿人'))
        with patch.object(profiles,'feed',return_value=[first]) as load:
            self.c.cycle()
            self.assertEqual(load.call_args.args[0]['sessdata'],'isolated-login')
        self.assertNotIn('isolated-login',str(self.run.call_args))
        saved=self.c.recent()[0]
        self.assertEqual(saved['access'],'独立会话')
        self.assertEqual(saved['via'],'账号首页')
        self.assertNotIn('isolated-login',str(self.c.view(model.budget(50))))
        self.c.state['after']=0
        with patch.object(profiles,'feed',side_effect=profiles.Failure('AUTH_REQUIRED')):
            self.c.cycle()
        self.assertIn('登录失效',self.c.state['message'])
        self.c.state['after']=0
        def revoke(*args):
            profiles.command(dict(op='bili-profile',mode='public',revision=0))
            return [dict(first,bvid='BV11A22b33c5')]
        with patch.object(profiles,'feed',side_effect=revoke):
            self.c.cycle()
        self.assertEqual(len(self.c.recent()),2)
        self.assertEqual(model.budget(50)['roamUsed'],1)
        self.feed.assert_not_called()
        self.run.assert_called_once()

    def test_parallel_pause_one_worker_retains_other_result_and_costs(self):
        self.configure(roamParallel=2)
        barrier=threading.Barrier(2,timeout=4)
        self.feed.side_effect=self.feeds
        def decide(kind,data,limit):
            response=self.scout(kind,data,limit)
            barrier.wait()
            if data['publicFeed'][0]['title']=='hn':
                with self.e.lock:self.session('hn','pause')
            return response
        self.run.side_effect=decide
        self.c.cycle()
        self.assertEqual(model.budget(50)['roamUsed'],2)
        self.assertEqual(model.budget(50)['used'],0)
        self.assertIsNone(self.c.record('itemhn'))
        self.assertEqual(self.c.record('itembili')['session'],self.c.state['workers']['bili']['session'])
        self.assertEqual(self.c.state['workers']['hn']['status'],'paused')
        self.assertFalse(self.c.occupied)
        other=channels.Channels(self.owner)
        self.assertEqual(other.state['workers']['hn']['status'],'paused')
        self.session('hn','resume')
        self.c.state['after']=0
        self.run.side_effect=self.scout
        self.c.cycle()
        self.assertEqual(self.c.record('itemhn')['session'],self.c.state['workers']['hn']['session'])
        self.assertEqual(model.budget(50)['roamUsed'],3)
        self.assertEqual(self.run.call_args.args[1]['sessionHistory'],[])

    def test_source_session_stop_and_replacement(self):
        self.feed.side_effect=self.feeds
        self.run.side_effect=self.scout
        self.c.cycle()
        prior=self.c.record('itemhn')['session']
        self.session('hn','end')
        self.configure(sources=['hn'])
        self.c.state['after']=0
        self.c.cycle()
        self.run.assert_called_once()
        self.session('hn','new')
        s=self.c.state['workers']['hn']
        self.assertNotEqual(prior,s['session'])
        with self.assertRaises(ValueError):
            self.c.command(dict(action='session',version=self.c.cfg['version'],operation='pause',
                                session=prior,revision=s['revision'],source='hn'))
        self.assertEqual(self.c.record('itemhn')['session'],prior)
        self.configure(sources=['v2'])
        self.configure(sources=['hn'])
        self.assertEqual(s['status'],'paused')

    def test_one_remaining_call_limits_parallel_dispatch(self):
        self.configure(roamLimit=1,roamParallel=3,sources=['hn','bili','v2'])
        self.feed.side_effect=self.feeds
        self.run.side_effect=self.scout
        for _ in range(2):
            self.c.state['after']=0
            self.c.cycle()
        self.run.assert_called_once()
        self.feed.assert_called_once()
        self.assertEqual(model.budget(50)['roamLeft'],0)

    def test_interrupted_screening_needs_confirmation(self):
        self.c.state['workers']['hn']['status']='screening'
        self.c.state['workers']['bili']['status']='reading'
        self.c.save()
        other=channels.Channels(self.owner)
        self.assertEqual(other.state['workers']['hn']['status'],'paused')
        self.assertEqual(other.state['workers']['bili']['status'],'idle')
        self.run.assert_not_called()

    def test_relative_weights_exclude_zero(self):
        from collections import Counter
        weights=dict(interest=0,near=1,unknown=3)
        self.configure(weights=weights)
        self.assertEqual(Counter(rs.angle(self.c.state,self.c.cfg) for _ in range(20)),{'near':5,'unknown':15})
        with self.assertRaises(ValueError):self.configure(weights={k:0 for k in weights})
        with self.assertRaises(ValueError):self.configure(roamParallel=9)

    def test_hn_follow_and_revoked_origin(self):
        self.configure(sources=['hn'])
        self.c.command(dict(version=self.c.cfg['version'],action='related',source='hn',event='event0'))
        self.assertEqual(rs.queue(self.c.state,'hn'),['hn:122'])
        self.run.assert_not_called()
        with self.assertRaises(ValueError):
            self.c.command(dict(version=self.c.cfg['version'],action='related',source='hn',event='event0'))
        self.feed.return_value=[dict(example(3),url='https://news.ycombinator.com/item?id=124')]
        self.run.side_effect=self.scout
        self.c.cycle()
        self.assertEqual(self.c.record('event3')['parentRoam'],'event0')
        self.assertEqual(self.c.record('event3')['via'],'同一投稿人')
        self.assertEqual(model.budget(50)['roamUsed'],1)
        self.assertEqual(model.budget(50)['used'],0)
        b=self.old['front'][-1]
        b['ref']=dict(source='hackernews',url=example()['url'])
        self.old['cfg']['sites']=['hackernews']
        self.c.command(dict(version=self.c.cfg['version'],action='related',source='hn',originJob='forest',originRoute=b['id']))
        self.old['cfg']['sites']=[]
        self.c.state['after']=0
        self.c.cycle()
        self.assertEqual(self.feed.call_count,1)
        self.assertEqual(rs.queue(self.c.state,'hn'),[])
        self.assertEqual(self.old['status'],'paused')

    def test_same_board_must_come_from_saved_event_and_can_cancel(self):
        self.configure(sources=['v2'])
        d=dict(version=self.c.cfg['version'],action='related',source='v2',event='event0',node='injected')
        with self.assertRaises(ValueError):self.c.command(d)
        self.c.save([dict(example(),source='V2EX',node='tech')])
        self.c.command(d)
        tasks=self.c.view(model.budget(50))['sessions'][0]['pendingFeeds']
        self.assertEqual(tasks,[dict(parentRoam='event0',label='同一板块',key='v2:tech')])
        self.c.command(dict(action='cancel-related',key='v2:tech',source='v2',version=self.c.cfg['version']))
        self.assertEqual(rs.queue(self.c.state,'v2'),[])
        self.run.assert_not_called()


class PublicFeeds(TestCase):
    def test_checked_author_and_board(self):
        import json
        with patch.object(channels,'build_opener') as opener,patch.object(pre.open_readers,'data') as item:
            item.return_value=dict(type='story',id=122,author='alice')
            body=opener.return_value.open.return_value.__enter__.return_value.read
            body.return_value=json.dumps(dict(hits=[dict(objectID=i,title='example',author=a)
                for i,a in [(122,'alice'),(124,'bob'),(125,'alice')]]))
            self.assertRaises(InterruptedError,channels.public_feed,'hn','hn:122',lambda:False)
            opener.assert_not_called()
            rows=channels.public_feed('hn','hn:122')
            self.assertEqual([v['url'].split('=')[-1] for v in rows],['125'])
            item.return_value['author']='other&query=untrusted'
            self.assertRaises(ValueError,channels.public_feed,'hn','hn:122')
            body.return_value=json.dumps([dict(id=i,title='sample',node=dict(name=k))
                for i,k in [(1,'other'),(2,'tech')]])
            rows=channels.public_feed('v2','v2:tech')
            self.assertEqual([v['url'] for v in rows],['https://www.v2ex.com/t/2'])
