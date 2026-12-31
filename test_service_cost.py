"""Offline model billing tests, no real gateway, credentials or model requests."""
import contextlib
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import agent_models as models
import model_bridge as bridge
import service_cost as prices


class Cost(TestCase):
    def setUp(self):
        root=Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(models,'FILE',root/'settings.json'))
        self.enterContext(patch.object(models,'LEGACY',root/'empty'))
        self.enterContext(patch.object(bridge,'LEDGER',root/'use.db'))
        self.enterContext(patch.object(bridge.flash,'connect',side_effect=lambda route:contextlib.nullcontext()))
        self.ask=self.enterContext(patch.object(bridge.flash,'ask',return_value=(
            dict(answer='本地样本'),dict(input=300,output=100,cached=100,tokens=400,model='example'))))
        self.cfg=models.command(dict(op='get'))
        self.cfg.update(op='save',limits={'default':{'money':10}})
        self.p=self.cfg['providers'][0]
        self.m=self.cfg['default']['model']
        self.p['rates']={self.m:dict(input=2000,output=4000,cached=1000)}
        self.j=dict(id='case1',goalId='first')

    def test_price_and_ledger(self):
        models.command(self.cfg)
        self.ask.assert_not_called()
        with bridge.scope_meter(self.j),bridge.charging('study'):
            bridge.run('mine',{},100)
        row,=bridge.service_today()['items']
        self.assertEqual((row['scope'],row['lane'],row['reported']),('case1','study','example'))
        self.assertEqual((row['cost'],row['held'],row['priced']),(900,None,1))
        self.assertEqual(prices.cost(self.p['rates'][self.m],300,100),1000)
        self.assertIsNone(prices.cost(self.p['rates'][self.m],None,100))
        self.assertIsNone(prices.cost(self.p['rates'][self.m],1,1,80))

    def test_estimated_caps_are_atomic_across_inflight_roles(self):
        self.cfg['limits']={'default':{'money':1}}
        models.command(self.cfg)
        a=models.resolve('mine')
        b=models.resolve('audit')
        a['_planned']=b['_planned']=6000
        with bridge.scope_meter(self.j):
            bridge.reserve('mine',100,a)
            with self.assertRaises(models.ConfigError):bridge.reserve('audit',100,b)
            self.assertEqual(bridge.per_study('case1/first'),1)
            self.assertEqual(bridge.budget(100)['used'],1)
            bridge._settle(a,dict(input=200,output=50))
            self.assertTrue(bridge.reserve('audit',100,b)[1])
        self.assertEqual(bridge.budget(100)['used'],2)

    def test_topic_cap_and_missing_usage_holds(self):
        self.cfg['limits']={'default':{'studyMoney':1}}
        models.command(self.cfg)
        def attempt(job):
            r=models.resolve('mine')
            r['_planned']=7000
            with bridge.scope_meter(job):
                bridge.reserve('mine',100,r)
                bridge._settle(r,None)
        attempt(self.j)
        with self.assertRaises(models.ConfigError):attempt(dict(self.j,goalId='second'))
        attempt(dict(id='case2'))
        rows=bridge.service_today()['items']
        self.assertEqual(len(rows),2)
        self.assertTrue(all(x['held']==7000 and x['cost'] is None for x in rows))

    def test_no_prices_or_bad_config(self):
        self.p['rates'][self.m]['input']=-1
        with self.assertRaises(models.ConfigError):models.command(self.cfg)
        self.p['rates']={}
        models.command(self.cfg)
        self.assertIn('单价',bridge.run('chat',{},100)['error'])
        self.ask.assert_not_called()
        self.assertEqual(bridge.service_today()['items'],[])

    def test_per_model_unknown_service_not_free(self):
        self.cfg['limits']={}
        self.p['rates']={}
        models.command(self.cfg)
        bridge.run('chat',{},100)
        row,=bridge.service_today()['items']
        self.assertEqual(row['priced'],0)
        self.assertIsNone(row['cost'])
        self.assertEqual(bridge.budget(100)['used'],0)
        self.assertEqual(bridge.budget(100)['questions'],0)
        self.assertEqual(bridge.budget(100)['chats'],1)
        self.assertEqual(row['lane'],'chat')

    def test_empty_price_and_explicit_zero_are_distinct(self):
        self.p['rates'][self.m]=dict(input=0,output=0)
        models.command(self.cfg)
        bridge.run('chat',{},100)
        row,=bridge.service_today()['items']
        self.assertEqual(row['cost'],0)
        self.assertEqual(row['priced'],1)
