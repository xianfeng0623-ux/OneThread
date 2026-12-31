"""Restore fixtures in a separate local space. No network, native profile or production data."""
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace
import archive_vault as vault
import knowledge_spaces as spaces
import model_bridge as model
from frontier import Frontier
from research_api import Research
from test_collaboration import seed,source
from verification import identity

class Vault(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        for mock in (patch.multiple(spaces,BASE=self.root,runtime=self.root,active=spaces.MAIN.copy(),
                                  REGISTRY=self.root/'spaces.sqlite'),
                     patch.object(model,'LEDGER',self.root/'model-usage.sqlite'),
                     patch.object(model,'run',side_effect=AssertionError('offline only')),
                     patch.object(spaces,'open_space',side_effect=AssertionError('no desktop'))):
            mock.start();self.addCleanup(mock.stop)
        self.e=Frontier(self.root/'investigation')
        self.addCleanup(self.e.close)
        self.owner=SimpleNamespace(engine=self.e,paused=True)
        j=seed(self.e)
        j.update(status='paused',track=True,outline={'items':[dict(title='手改分支',manual=True)]})
        j['front'][0]['userHold']=True
        self.e.store(j,[source()])
        self.e.save(j)
        with self.e.con() as db:
            db.execute("insert into settings values('global-pause','1')")
            db.execute("insert into settings values('crew:forest','{}')")
        self.assertEqual(model.reserve('mine',10),(1,True))
        (self.root/'agent-models.json').write_text('fixture',encoding='utf8')
        (self.root/'source-accounts.dpapi').write_bytes(b'fixture')
        self.info=vault.command(self.owner,dict(op='create'))['info']
        self.folder=self.root/'research-backups'/self.info['id']

    def restore(self,name='待核对'):
        return vault.command(self.owner,dict(op='restore-space',id=self.info['id'],name=name))

    def test_restore_in_new_space_and_open_twice(self):
        row=self.restore()
        new=Path(row['path'])
        self.assertEqual(spaces.lookup(row['space']['id'])['name'],'待核对')
        self.assertFalse((new/'agent-models.json').exists())
        self.assertFalse((new/'source-accounts.dpapi').exists())
        self.assertFalse((new/'edge').exists())
        self.assertEqual(vault.verify(self.folder),self.info)
        with patch.object(model,'LEDGER',new/'model-usage.sqlite'):
            for _ in range(2):
                restored=Research(new/'investigation',video_source=lambda:[])
                try:
                    self.assertTrue(restored.paused)
                    self.assertFalse(restored.alive())
                    j=restored.engine.jobs['forest']
                    self.assertEqual(j['status'],'paused')
                    self.assertTrue(j['track'])
                    self.assertTrue(j['front'][0]['userHold'])
                    self.assertEqual(j['outline']['items'][0]['title'],'手改分支')
                    self.assertEqual(restored.engine.doc(identity(source())),source())
                    self.assertEqual(model.budget(10)['used'],1)
                finally:restored.close()
        self.assertEqual(self.e.jobs['forest']['status'],'paused')
        self.assertEqual(model.budget(10)['used'],1)

    def test_active_source_and_invalid_selection_rejected(self):
        self.owner.paused=False
        with self.assertRaises(ValueError):vault.command(self.owner,dict(op='create'))
        with self.assertRaises(ValueError):vault.command(self.owner,dict(op='verify',id='../x'))
        with self.assertRaises(ValueError):self.restore('个人空间')
        self.assertEqual(len(spaces.command(dict(op='list'))['spaces']),1)
        self.assertEqual(list((self.root/'spaces').iterdir()),[])

    def test_corruption_with_same_row_count_rejected(self):
        import contextlib
        with contextlib.closing(sqlite3.connect(self.folder/vault.FILES[0])) as db,db:
            db.execute("update jobs set body=json_set(body,'$.track',0)")
        with self.assertRaises(ValueError):self.restore()
        self.assertEqual(len(spaces.command(dict(op='list'))['spaces']),1)

    def test_mismatch_during_copy_and_dry_run(self):
        target=self.root/'stage'
        info=vault.restore_copy(self.folder,target)
        self.assertEqual(info['id'],self.info['id'])
        for name,schema in zip(vault.FILES,vault.REQUIRED):
            self.assertEqual(vault.inspect_copy(target/name,schema),info['files'][name])
        with self.assertRaises(ValueError):vault.restore_copy(self.folder,target)
        real=vault.shutil.copyfile
        def damaged(src,dest):
            import contextlib
            real(src,dest)
            if dest.name=='research.sqlite':
                with contextlib.closing(sqlite3.connect(dest)) as db,db:
                    db.execute("update jobs set body=json_set(body,'$.topic','changed')")
        with patch.object(vault.shutil,'copyfile',side_effect=damaged):
            with self.assertRaises(ValueError):self.restore()
        self.assertEqual(len(spaces.command(dict(op='list'))['spaces']),1)

    def test_paired_scope_and_new_space(self):
        import personal_snapshot as appendix
        import json
        data={k:[] for k in appendix.LISTS}
        data.update({k:{} for k in appendix.OBJECTS})
        data.update(schema=1,notes=[dict(id="a",parent="",text="私人批注")],forgotten=["removed:m1"],
                    reminders=[dict(id="a",label="核对",time=123,source="手动",notify=False)])
        create=lambda d:vault.command(self.owner,dict(op='create-paired',personal=d))['info']
        for invalid in [dict(data,chats=[]),dict(data,reminders=[dict(notify=True)]),dict(data,permissions={})]:
            with self.assertRaises(ValueError):create(invalid)
        job=self.e.jobs['forest']
        job['team']={'roles':{'mine':dict(lastReuse=dict(keys=['old']),memory=[dict(note='经验',reuse=dict(token='old'))])}}
        self.e.save(job)
        info=create(data)
        cipher=self.root/'research-backups'/info['id']/appendix.NAME
        self.assertNotIn("私人批注".encode(),cipher.read_bytes())
        self.assertNotIn("私人批注",json.dumps(info,ensure_ascii=False))
        restored=vault.command(self.owner,dict(op='restore-space',id=info['id'],name="联合恢复"))
        target=Path(restored['path'])
        engine=Frontier(target/'investigation')
        self.addCleanup(engine.close)
        def request(op,**kw):
            return vault.command(SimpleNamespace(engine=engine),dict(op=op,**kw))
        token=request('list')['pending']
        self.assertTrue(token)
        self.assertNotIn('reuse',engine.jobs['forest']['team']['roles']['mine']['memory'][0])
        self.assertIn('reuse',job['team']['roles']['mine']['memory'][0])
        with self.assertRaises(ValueError):request('finish-appendix',token='incorrect')
        with self.assertRaises(ValueError):vault.command(self.owner,dict(op='preview-appendix',token=token))
        self.assertEqual(request('preview-appendix',token=token)['state'],data)
        self.assertTrue(request('finish-appendix',token=token)['done'])
        self.assertFalse(request('list')['pending'])
        self.assertTrue(cipher.exists())
        self.assertFalse((target/appendix.NAME).exists())
        cipher.write_bytes(cipher.read_bytes()[:-10])
        with self.assertRaises(ValueError):vault.verify(cipher.parent)
