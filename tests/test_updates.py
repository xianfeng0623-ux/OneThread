"""Offline release contract. All signing material exists in memory for this test only."""
import base64
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from unittest.mock import patch

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import rsa
from app.updater import packages as pkg, service
from tools.sign_release import sign
from tools.privacy import check

VERSION=(Path(__file__).resolve().parents[1]/'VERSION').read_text().strip()

class Response(io.BytesIO):
    def __init__(self,data,offset):
        super().__init__(data[offset:])
        self.status=206 if offset else 200
        self.headers={'Content-Range':f'bytes {offset}-{len(data)-1}/{len(data)}'}

class Delivery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key=rsa.generate_private_key(public_exponent=65537,key_size=3072)
        cls.public=base64.b64encode(cls.key.public_key().public_numbers().n.to_bytes(384,'big')).decode()

    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        folder=self.root/'artifacts'
        folder.mkdir()
        self.folder=folder
        packs={}
        for k in pkg.REQUIRED+pkg.OPTIONAL:
            f=folder/('OneThread-'+k+'.zip')
            name,value=('release.pub',self.public) if k=='core' else (k+'/file.txt','fixture')
            with zipfile.ZipFile(f,'w') as z:z.writestr(name,value)
            tree=hashlib.sha256(pkg.canonical({name:hashlib.sha256(value.encode()).hexdigest()})).hexdigest()
            packs[k]=dict(name=f.name,tree=tree,sha256=pkg.digest(f),size=f.stat().st_size)
        for flavor in ('full','online','standard'):
            f=folder/f'OneThread-{VERSION}-{flavor}-x64.exe'
            f.write_bytes(b'fixture')
        desc=dict(name=f.name,size=f.stat().st_size,sha256=pkg.digest(f))
        self.feed=dict(app='OneThread',channel='stable',schema=1,version=VERSION,installer=desc,packages=packs)
        (folder/'manifest.json').write_bytes(pkg.canonical(self.feed))
        (folder/'使用说明.md').write_bytes(b'test')
        sums=''.join(f'{pkg.digest(p)}  {p.name}\n' for p in folder.iterdir())
        (folder/'SHA256.txt').write_text(sums,encoding='utf8')

    def test_signed_draft_and_wrong_channel(self):
        sign(self.folder,'stable',self.key,self.public)
        msg=(self.folder/'updates.json').read_bytes()
        self.assertEqual(pkg.verify(msg,self.public,'stable'),self.feed)
        for line in (self.folder/'SHA256.txt').read_text('utf8').splitlines():
            digest,name=line.split('  ',1)
            self.assertEqual(pkg.digest(self.folder/name),digest)
        with self.assertRaises(ValueError):pkg.verify(msg,self.public,'beta')
        forged=dict(json.loads(msg),body=base64.b64encode(b'{}').decode())
        with self.assertRaises(InvalidSignature):pkg.verify(json.dumps(forged),self.public,'stable')

    def test_tampered_draft(self):
        (self.folder/'OneThread-core.zip').write_bytes(b'corrupt')
        with self.assertRaises(ValueError):sign(self.folder,'stable',self.key,self.public)
        self.assertFalse((self.folder/'updates.json').exists())

    def test_partial_download_and_cache(self):
        item=self.feed['installer']
        data=b'fixture'
        (self.root/(item['sha256']+'.part')).write_bytes(data[:2])
        def open_range(url,n):
            self.assertEqual(n,2)
            return Response(data,n)
        p=pkg.fetch('mock',item,self.root,opener=open_range)
        self.assertEqual(pkg.fetch('mock',item,self.root,opener=None),p)
        self.assertEqual(p.read_bytes(),data)
        p.unlink()
        with self.assertRaises(ValueError):
            pkg.fetch('mock',item,self.root,opener=lambda *args:Response(b'changed',0))

    def test_delta_and_rollback_plan(self):
        base=dict(version='0.0.1',packages={})
        cache=self.root/'cache'
        for i in self.feed['packages'].values():
            pkg.fetch('',i,cache,opener=lambda _,n:Response((self.folder/i['name']).read_bytes(),n))
        first=self.root/'first'
        local=pkg.assemble(self.root,first,base,self.feed,pkg.plan(base,self.feed,['speech']),cache)
        choice=pkg.plan(local,self.feed,['memory'])
        self.assertEqual(choice['changed'],['memory'])
        self.assertEqual(choice['removed'],['speech'])
        pkg.assemble(first,self.root/'second',local,self.feed,choice,cache)
        self.assertTrue((first/'speech/file.txt').exists())
        self.assertFalse((self.root/'second/speech').exists())
        with self.assertRaises(ValueError):pkg.plan(local,base,[])
        (first/'release.pub').write_bytes(b'corrupt')
        with self.assertRaises(ValueError):pkg.assemble(first,self.root/'bad',local,self.feed,choice,cache)

    def test_path_and_network_policy(self):
        for name in ['../bad','//host/share','CON','file:bad','D:/bad','./file','a\\b','bad.']:
            with self.assertRaises(ValueError):pkg.checked_path(self.root,name)
        for url in ['http://demo.invalid','https://test@demo.invalid','https://demo.invalid/?p=1']:
            with self.assertRaises(ValueError):pkg.origin(url)
        with self.assertRaises(ValueError):service.discard_staging(self.folder)
        self.assertTrue(self.folder.is_dir())

    def test_rollback_only_after_confirmation(self):
        import knowledge_spaces
        with patch.object(service,'is_available',True), patch.dict(knowledge_spaces.active,id='home'), \
             patch.object(service,'preferences',return_value={}), patch.object(service,'apply') as apply, \
             patch.object(service,'describe',return_value={}):
            service.command({'op':'rollback'},None)
            apply.assert_not_called()
            service.command({'op':'rollback','confirmed':True},None)
            apply.assert_called_once_with(True,None)

    def setup_user(self,mode='ask'):
        import knowledge_spaces
        root=self.root/'installed'
        root.mkdir()
        (root/'VERSION').write_text('1.1.0')
        (root/'release.pub').write_text(self.public)
        (root/'.onethread-install').write_bytes(b'test')
        (root/'installed.json').write_bytes(pkg.canonical(dict(version='1.1.0',packages={})))
        base=self.root/'settings'
        self.enterContext(patch.multiple(service,ROOT=root,BASE=base,PREF=base/'settings.json',
            CACHE=base/'cache',OLD=self.root/'old',NEXT=self.root/'next',feed=None,
            STATE=dict(stage='idle'),is_available=True))
        self.enterContext(patch.object(service.env,'CHANNEL','stable'))
        self.enterContext(patch.dict(knowledge_spaces.active,id='home'))
        service.save(dict(mode=mode))
        sign(self.folder,'stable',self.key,self.public)
        self.raw=(self.folder/'updates.json').read_bytes()
        def open_feed(url):
            self.assertEqual(url,pkg.ORIGIN+'/latest/download/updates.json')
            return Response(self.raw,0)
        return self.enterContext(patch.object(pkg,'remote',side_effect=open_feed))

    def test_daily_check_and_verified_cache_after_restart(self):
        remote=self.setup_user()
        service.check(True)
        self.assertEqual(service.describe()['next'],VERSION)
        self.assertEqual(service.STATE['stage'],'checked')
        service.STATE=dict(stage='idle')
        service.feed=None
        service.check(True)
        self.assertEqual(service.describe()['next'],VERSION)
        self.assertEqual(remote.call_count,1)
        service.command({'op':'skip'},None)
        service.check(True)
        self.assertEqual(service.STATE['stage'],'idle')
        with patch.object(service.time,'time',return_value=service.preferences()['checked']+86401):
            service.check(True)
        self.assertEqual(remote.call_count,2)
        self.assertEqual(service.STATE['stage'],'idle')
        service.check(False)
        self.assertEqual(service.STATE['stage'],'checked')

    def test_manual_policy_and_concurrent_check(self):
        remote=self.setup_user('manual')
        service.check(True)
        remote.assert_not_called()
        def checking(url):
            self.assertEqual(service.command({'op':'status'},None)['stage'],'checking')
            service.check(False)
            return Response(self.raw,0)
        remote.side_effect=checking
        service.check(False)
        remote.assert_called_once()
        self.assertEqual(service.STATE['stage'],'checked')

    def test_no_automatic_install_or_optional_additions(self):
        self.setup_user('download')
        fetch_file=pkg.fetch
        def fetch(url,item,cache,progress):
            self.assertIn('/download/v'+VERSION+'/',url)
            return fetch_file(url,item,cache,progress,opener=lambda _,n:Response((self.folder/item['name']).read_bytes(),n))
        with patch.object(pkg,'fetch',fetch),              patch.object(service,'apply') as apply,patch.object(service.threading.Thread,'start',lambda t:t.run()):
            service.check(True)
            self.assertEqual(service.STATE['stage'],'ready')
            self.assertEqual(set(service.STATE['choice']['wanted']),set(pkg.REQUIRED))
            self.assertTrue((service.NEXT/'installed.json').is_file())
            service.command({'op':'apply'},None)
            apply.assert_not_called()
            service.command({'op':'apply','confirmed':True},None)
            apply.assert_called_once_with(False,None)

    def test_bad_signed_cache_cannot_start_download(self):
        remote=self.setup_user('download')
        bad=json.loads(self.raw)
        bad['body']=base64.b64encode(b'{}').decode()
        self.raw=pkg.canonical(bad)
        (service.BASE/'last-signed.json').write_bytes(self.raw)
        service.save(dict(mode='download',checked=int(service.time.time())))
        with patch.object(service,'start') as start:
            service.check(True)
            remote.assert_called_once()
            self.assertEqual(service.STATE['stage'],'error')
            self.assertIn('签名',service.STATE['error'])
            start.assert_not_called()

    def test_background_schedule_obeys_shutdown(self):
        self.setup_user()
        from unittest.mock import Mock
        stop=Mock()
        stop.wait.side_effect=[False,False,True]
        with patch.object(service.threading.Thread,'start',lambda t:t.run()),patch.object(service,'check') as check:
            service.schedule(stop)
            self.assertEqual(check.call_count,2)
            check.assert_called_with(True)

    def test_private_data_not_eligible_for_commit(self):
        for name in ['.env','runtime/file','User Data/Login Data','sample.dpapi','x/.ssh/key','app/user.session']:
            with self.assertRaises(ValueError):check(name,b'')
        value=b'sk-'+b'x'*42
        with self.assertRaises(ValueError) as error:check('module.py',value)
        self.assertNotIn(value.decode(),str(error.exception))
