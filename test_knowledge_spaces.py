"""Offline checks. Only temporary spaces, no real collector, desktop or model."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import knowledge_spaces as spaces


class SpaceTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        settings = patch.multiple(spaces, BASE=self.root, REGISTRY=self.root/'spaces.sqlite',
                                  runtime=self.root, active=spaces.MAIN.copy())
        settings.start()
        self.addCleanup(settings.stop)
        self.work = self.call('create', name='研发')['spaces'][-1]['id']
        self.other = self.call('create', name='学习')['spaces'][-1]['id']

    def call(self, op, **params):
        return spaces.command(dict(op=op, **params))

    def test_origins_and_permissions(self):
        self.assertEqual(len({spaces.lookup(i)['port'] for i in ('personal',self.work,self.other)}),3)
        for bad in ('../', self.work+'/..', None, '0'*32):
            with self.assertRaises(ValueError): spaces.lookup(bad)
        for name in ('研发', ' ', '<a>'):
            with self.assertRaises(ValueError): self.call('create', name=name)
        spaces.active=spaces.lookup(self.work)
        self.assertFalse(self.call('list')['collector'])
        self.assertTrue(self.call('sources',allow=True)['collector'])
        spaces.active=spaces.lookup(self.other)
        self.assertFalse(spaces.allowed('collector'))
        spaces.active=spaces.lookup(self.work)
        self.assertFalse(self.call('sources',allow=False)['collector'])

    def test_grant(self):
        for target,body in (('personal','test'),(self.work,'token: sensitive'),(self.work,' ')):
            with self.assertRaises(ValueError): self.call('share',id=target,subject='摘要',text=body)
        grant=self.call('share',id=self.work,subject='摘要',text='仅分享这一句')['grants'][0]
        self.assertNotIn('body',grant)
        key=grant['id']
        spaces.active=spaces.lookup(self.other)
        self.assertFalse(self.call('list')['grants'])
        with self.assertRaises(ValueError): self.call('read',id=key)
        spaces.active=spaces.lookup(self.work)
        self.assertEqual(self.call('read',id=key)['body'],'仅分享这一句')
        with self.assertRaises(ValueError): self.call('revoke',id=key)
        spaces.active=spaces.MAIN
        self.call('revoke',id=key)
        spaces.active=spaces.lookup(self.work)
        self.assertFalse(self.call('list')['grants'])
        with self.assertRaises(ValueError): self.call('read',id=key)
        with spaces.catalog() as db:
            self.assertEqual(tuple(db.execute('SELECT subject,body FROM grants').fetchone()),(None,None))

    def test_clean_process(self):
        subprocess.run([sys.executable,'-X','utf8','-B','-c',"""
import sys,os,knowledge_spaces as s
from pathlib import Path
s.BASE=Path(sys.argv[1])
s.REGISTRY=s.BASE/'spaces.sqlite'
s.select(sys.argv[2])
import agent_models, source_accounts, build, web_search, model_bridge, chat_media
assert 'OPENAI_API_KEY' not in os.environ
assert s.runtime==s.BASE/'spaces'/sys.argv[2]
for f in [agent_models.FILE,agent_models.LEGACY,source_accounts.FILE,web_search.FILE,
          model_bridge.LEDGER,build.DB,chat_media.OCR_TEMP]:
    assert f.parent==s.runtime,f
assert not s.allowed('collector')
assert build.snapshot()==[]
assert 'space-create' in build.html()
assert not agent_models.initial()['providers'][0]['vault']
try:agent_models.resolve('chat')
except agent_models.ConfigError:pass
else:raise AssertionError('unexpected model inheritance')
""",str(self.root),self.work],env={**os.environ,'OPENAI_API_KEY':'fake-only'},cwd=spaces.ROOT,
                       check=True,timeout=25)
