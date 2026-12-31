"""Synthetic role memories, with no model, platform, or account calls."""
from unittest.mock import patch
import unittest
import test_collaboration as suite
from collaboration import learn
import role_experience as xp


class Reuse(unittest.TestCase):
    open=suite.TeamTests.open

    def setUp(self):
        suite.TeamTests.setUp(self)
        task=self.c.enqueue(self.j,'user','mine','测量记录')
        learn(self.j['team'],'mine','林冠高度','这行是临时工作','参考采样日期',task,self.j)
        self.other=self.e.launch('river','河道调查',dict(ai=True,sites=['bilibili','zhihu']),False)
        self.j['status']='paused'
        self.e.save(self.j)
        self.model.side_effect=lambda *a:dict(value=dict(report='核对日期'))
        self.row=self.get()
        self.grant=dict(id=self.j['id'],role='mine',op='team-reuse',entry=self.row['id'],revision=self.row['revision'],enable=True)

    def get(self):
        return self.c.command(dict(op='team',id=self.j['id']))['roles']['mine']['memory'][0]

    def revoke(self):
        return self.c.command(dict(self.grant,enable=False,token=self.get()['reuse']['token']))

    def test_selected_recipient_changed_goal_and_revocation(self):
        third=self.e.launch('hills','山地调查',dict(ai=True,sites=['bilibili','zhihu']),False)
        target=xp.target_key(self.other)
        grant=dict(self.grant,target='river',targetKey=target)
        with self.assertRaises(ValueError):self.c.command(dict(grant,targetKey='outdated'))
        self.c.command(grant)
        scoped=self.c.command(dict(op='team-grants'))['grants']
        self.assertEqual(len(scoped),1)
        self.assertEqual(scoped[0]['scope'],self.other['topic'])
        self.assertTrue(scoped[0]['active'])
        self.assertTrue(xp.pool(self.e,self.other,'scout'))
        self.assertFalse(xp.pool(self.e,third,'mine'))
        token=scoped[0]['token']
        ctx=self.c.view(self.j,'','mine',{},'采样日期')
        self.assertNotIn(token,str(ctx))
        self.other['goalId']='new-goal'
        self.assertFalse(xp.pool(self.e,self.other,'scout'))
        stale=self.c.command(dict(op='team-grants'))['grants'][0]
        self.assertFalse(stale['active'])
        self.assertNotIn('参考采样日期',str(stale))
        revoke=dict(op='team-grant-revoke',id='forest',role='mine',entry=stale['entry'],
                    revision=stale['revision'],token=token)
        self.assertEqual(self.c.command(revoke),{'grants':[]})
        self.c.command(self.grant)
        with self.assertRaises(ValueError):self.c.command(revoke)
        self.assertTrue(xp.pool(self.e,third,'mine'))

    def test_recipient_id_reuse_does_not_restore_access(self):
        self.c.command(dict(self.grant,target='river',targetKey=xp.target_key(self.other)))
        self.e.jobs.pop('river')
        new=self.e.launch('river','河道调查',dict(ai=True,sites=['bilibili','zhihu']),False)
        self.assertNotEqual(xp.target_key(self.other),xp.target_key(new))
        self.assertFalse(xp.pool(self.e,new,'scout'))

    def test_reference_only_with_consent_and_filters(self):
        self.assertFalse(xp.pool(self.e,self.other,'scout'))
        self.c.command(self.grant)
        self.assertTrue(self.get()['reusable'])
        self.assertFalse(xp.pool(self.e,self.other,'audit'))
        self.assertFalse(xp.pool(self.e,self.other,'chat'))
        self.assertTrue(xp.pool(self.e,self.other,'scout'))
        self.other['cfg']['sites']=['zhihu']
        self.assertFalse(xp.pool(self.e,self.other,'scout'))
        self.other['cfg']['sites']=['bilibili','zhihu']
        self.e.prefs['sites']=['bilibili']
        self.assertFalse(xp.pool(self.e,self.other,'scout'))
        self.revoke()
        self.j['private']=['群消息']
        with self.assertRaises(ValueError):self.c.command(self.grant)
        self.assertFalse(self.get()['canReuse'])

    def test_revoke_during_recall_cancels_before_dispatch(self):
        self.c.command(self.grant)
        def retract(*args):
            self.revoke()
            return [(0,.88)]
        with patch('memory_bridge.recall',side_effect=retract):
            response=self.c.call('scout',dict(topic='河道调查'),100,j=self.other)
        self.assertIn('error',response)
        self.model.assert_not_called()
        self.assertEqual(self.j['status'],'paused')

    def test_resume_no_duplicate_and_receipt_hidden_on_revoke(self):
        self.c.command(self.grant)
        with self.assertRaises(ValueError):self.c.command(self.grant)
        self.e.close()
        self.open()
        self.j=self.e.jobs['forest']
        self.other=self.e.jobs['river']
        with patch('memory_bridge.recall',return_value=[(0,.76)]) as recall:
            self.c.call('scout',dict(topic='河道调查'),100,j=self.other)
            recall.assert_called_once_with('河道调查',['林冠高度 参考采样日期'])
        ctx=self.model.call_args.args[1]['_crew']
        self.assertEqual(ctx['priorExperience'],[dict(focus='林冠高度',note='参考采样日期',at=self.row['at'])])
        self.assertNotIn('这行是临时工作',str(ctx))
        self.assertNotIn('参考采样日期',str(self.other['team']))
        def receipt():
            return self.c.command(dict(op='team',id=self.other['id']))['roles']['scout']['borrowed']
        self.assertEqual(receipt()['items'][0]['job'],'forest')
        review=dict(op='team-receipt',id=self.other['id'],role='scout')
        self.assertEqual(self.c.command(review)['borrowed'],receipt())
        self.revoke()
        self.assertEqual(self.c.command(review)['borrowed']['items'],[])
        self.assertEqual(receipt()['items'],[])
        self.assertEqual(self.j['status'],'paused')

    def test_task_rechecks_before_result_commit(self):
        self.c.command(self.grant)
        def revoke(*args):
            self.revoke()
            return dict(value=dict(report='过期任务'))
        self.model.side_effect=revoke
        task=self.c.enqueue(self.other,'user','mine','核查水文站')
        with patch('memory_bridge.recall',return_value=[(0,.88)]):
            self.c.prepare(self.other,task)
            self.c.execute(self.other,task)
        self.assertNotIn('过期任务',str(task))
        self.assertEqual(task['status'],'ready')
        self.assertFalse(xp.pool(self.e,self.other,'mine'))
