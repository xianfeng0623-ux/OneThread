"""Offline regression cases. No changes to user configuration or model calls."""
from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import patch

import agent_models as settings
import model_bridge as bridge
import memory_bridge as memory


class ModelInheritance(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(settings, 'FILE', folder/'providers.json'))
        self.enterContext(patch.object(settings, 'LEGACY', folder/'absent'))
        self.enterContext(patch.object(bridge, 'LEDGER', folder/'journal.sqlite'))
        self.cfg = settings.command(dict(op='get'))
        self.cfg.update(op='save', teams={'investigator':{'effort':'high'}},
                        roles={'mine':{'provider':'local','model':'buddy:deepseek-v4-pro'}},
                        limits={'default':{'daily':1},'investigator':{'parallel':1}})

    def test_preserve_and_override(self):
        settings.command(self.cfg)
        self.assertEqual(settings.resolve('mine')['effort'],'high')
        self.assertEqual(settings.resolve('mine')['model'],'buddy:deepseek-v4-pro')
        self.assertEqual(settings.resolve('mine')['origin']['effort'],'调查员')
        self.assertEqual(settings.resolve('chat')['effort'],'off')
        self.assertEqual(settings.resolve('chat',{**self.cfg['default'],'effort':'max'})['origin']['effort'],'本次指定')
        self.assertEqual(settings.resolve('chat')['effort'],'off')
        self.assertFalse(bridge.LEDGER.exists())

    def test_reserve_and_settle(self):
        settings.command(self.cfg)
        route=settings.resolve('mine')
        with bridge.service_slot(route,'mine','prompt',{}):
            with self.assertRaises(settings.ConfigError):
                with bridge.service_slot(route,'mine','prompt',{}): pass
            bridge.reserve('mine',100,route)
        bridge._settle(route,dict(input=12,output=3,tokens=15))
        with self.assertRaises(settings.ConfigError):
            bridge.reserve('mine',100,settings.resolve('mine'))
        item,=bridge.service_today()['items']
        self.assertEqual((item['count'],item['total'],item['status']),(1,15,'已完成'))
        self.assertEqual(bridge.budget(100)['used'],1)

    def test_bad_settings(self):
        self.cfg['limits']['default']['daily']=-1
        with self.assertRaises(settings.ConfigError):settings.command(self.cfg)
        self.assertFalse(settings.FILE.exists())


class LocalMemory(unittest.TestCase):
    def test_credentials_excluded(self):
        self.assertFalse(memory.safe("密钥是 test-dummy"))
        self.assertFalse(memory.safe("password=not-a-real-value"))
        self.assertTrue(memory.safe("我想降低每月订阅预算"))
        self.assertEqual(memory.recall('偏好',['cookie=private']),[])

    @unittest.skipUnless(memory.PY.is_file(),'optional Mem0 environment absent')
    def test_local_recall_and_erasure(self):
        sample=['家里电脑的显卡有十二GB显存','我的常用开发语言是 Python','本季度软件预算不超过三百元','喜欢下班后听音乐']
        query='购买工具最多能花多少钱'
        self.assertEqual(memory.recall(query,sample)[0][0],2)
        sample[2]='目前的预算是五百元'
        self.assertEqual(memory.recall(query,sample)[0][0],2)
        del sample[2]
        self.assertEqual(memory.recall(query,sample),[])
        self.assertEqual(memory.recall(query,[]),[])
        with patch.object(memory,'PY',Path('missing-interpreter')):
            self.assertIsNone(memory.recall(query,sample))

class ArchiveVault(unittest.TestCase):
    def test_snapshot_and_restore_without_overwriting(self):
        import archive_vault as vault
        import sqlite3,contextlib
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            with contextlib.closing(sqlite3.connect(root/'one.db')) as db,db:
                db.executescript("""
                create table jobs(id,body); create table docs(id); create table members(job,doc);
                create table settings(k,v);insert into settings values('global-pause',1);
                insert into jobs values('j','{"status":"paused","track":true}');
                insert into docs values('d');""")
            with patch.object(bridge,'LEDGER',root/'two.db'):
                bridge.reserve('chat',10)
            store=root/'snapshots'
            info=vault.create(store,[root/'one.db',root/'two.db'])
            folder=store/info['id']
            out=root/'restored'
            vault.restore_copy(folder,out)
            with vault.read_db(out/vault.FILES[0]) as db:
                job=json.loads(db.execute('select body from jobs').fetchone()[0])
                self.assertEqual(job,dict(status='paused',track=True))
                self.assertEqual(db.execute('select v from settings').fetchone()[0],1)
            with self.assertRaises(ValueError):vault.restore_copy(folder,out)
            with (folder/vault.FILES[0]).open('ab') as stream:stream.write(b'damaged')
            with self.assertRaises(ValueError):vault.restore_copy(folder,root/'bad')
            self.assertFalse((root/'bad').exists())
