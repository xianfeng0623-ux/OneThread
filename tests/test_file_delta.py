"""Offline file update tests with a range-only origin and isolated program files."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import hashlib
import io
import os
import unittest
import zipfile

from app.updater import delta, packages as pkg, service


class FileUpdate(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cache = self.root / 'cache'
        self.cache.mkdir()
        self.stage = self.root / 'stage'
        self.local = dict(version='1.2.0', packages={})
        self.feed = dict(version='1.2.1', packages={}, app='OneThread', channel='stable', schema=1)
        self.keep = os.urandom(100000)
        self.files = {'large': self.keep, 'sub/更改.txt': b'before', 'gone': b'old'}
        for name, data in self.files.items():
            path = self.root / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(data)
        self.local['packages']['core'] = dict(sha256='a'*64, files=self.hashes(self.files))
        self.ranges = []
        self.enterContext(patch.object(pkg, 'remote', self.request))
        self.target({'large': self.keep, 'sub/更改.txt': b'after', 'new': b'new file', 'empty': b''})

    @staticmethod
    def hashes(files):
        return {n: hashlib.sha256(data).hexdigest() for n, data in files.items()}

    def target(self, files):
        f = io.BytesIO()
        with zipfile.ZipFile(f, 'w', zipfile.ZIP_DEFLATED) as z:
            for n, data in files.items():
                z.writestr(n, data)
        self.blob = f.getvalue()
        self.item = dict(name='test.zip', sha256=hashlib.sha256(self.blob).hexdigest(),
                         size=len(self.blob), tree=hashlib.sha256(pkg.canonical(self.hashes(files))).hexdigest())
        self.feed['packages']['core'] = self.item

    def request(self, url, first, last):
        self.ranges.append((first, last))
        r = io.BytesIO(self.blob[first:last+1])
        r.status = 206
        r.headers = {'Content-Range': f'bytes {first}-{last}/{len(self.blob)}'}
        return r

    def inspect(self):
        return delta.inspect(self.root, self.local['packages']['core'], self.item, 'mock')

    def apply(self, part):
        choice = delta.select(dict(changed=['core'], wanted=['core'], size=len(self.blob)), {'core':part})
        self.assertEqual(choice['size'], part.size)
        delta.download(self.cache, part, lambda *_:None)
        return pkg.assemble(self.root,self.stage,self.local,self.feed,choice,self.cache,{'core':part})

    def test_sparse_reads_resume_delete_and_new_file(self):
        part = self.inspect()
        self.assertEqual(set(part.reuse), {'large'})
        self.assertEqual(part.removed, 1)
        info, first = part.entries[0]
        delta.part_path(self.cache, part, first).write_bytes(self.blob[first:first+2])
        inv = self.apply(part)
        self.assertIn((first+2, first+info.compress_size-1), self.ranges)
        self.assertEqual(sum(b-a+1 for a,b in self.ranges), part.metadata+part.size-2)
        self.assertLess(part.size+part.metadata, 5000)
        self.assertEqual((self.stage/'sub/更改.txt').read_bytes(), b'after')
        self.assertEqual((self.root/'sub/更改.txt').read_bytes(), b'before')
        self.assertFalse((self.stage/'gone').exists())
        self.assertEqual(set(inv['packages']['core']['files']), {'large','sub/更改.txt','new','empty'})

    def test_delete_only(self):
        self.target({'large':self.keep})
        part = self.inspect()
        self.assertEqual(part.size, 0)
        self.apply(part)
        self.assertEqual((self.stage/'large').read_bytes(), self.keep)

    def test_signed_tree_rejects_wrong_files_even_with_valid_zip(self):
        self.item['tree'] = '0'*64
        with self.assertRaises(ValueError):
            self.apply(self.inspect())
        self.assertFalse((self.stage/'installed.json').exists())

    def test_local_change_after_scan_blocks_installation(self):
        part = self.inspect()
        (self.root/'large').write_bytes(b'tampered')
        with self.assertRaises(ValueError):
            self.apply(part)

    def test_bad_range_or_traversal(self):
        with patch.object(pkg, 'remote', lambda url,a,b:self.request(url,a-1,b)):
            with self.assertRaises(ValueError):
                self.inspect()
        self.target({'../test':b'invalid'})
        with self.assertRaises(ValueError):
            self.inspect()

    def test_unsupported_mirror_needs_confirmation(self):
        for k in pkg.REQUIRED[1:]+pkg.OPTIONAL:
            self.feed['packages'][k] = self.local['packages'][k] = dict(self.item)
        with patch.multiple(service, ROOT=self.root, STATE={}, patches={}, feed=None,
                            PREF=self.root/'no-file', inventory=lambda:self.local), \
             patch.object(service, 'start') as start, patch.object(pkg, 'remote', side_effect=OSError):
            service.offer(self.feed, dict(skip='',mode='download'), True)
            start.assert_not_called()
            self.assertEqual(service.STATE['fallback'], ['core'])
            self.assertEqual(service.STATE['choice']['size'], len(self.blob))

    def test_corrupt_cached_chunk_is_rejected_and_retry_works(self):
        part = self.inspect()
        info, first = part.entries[0]
        cache_file = delta.part_path(self.cache, part, first)
        cache_file.write_bytes(b"!" * info.compress_size)
        with self.assertRaises((zipfile.BadZipFile, EOFError, delta.zlib.error, ValueError)):
            self.apply(part)
        self.assertFalse(cache_file.exists())
        self.stage = self.root / "retry"
        self.apply(part)
        self.assertEqual((self.stage/info.filename).read_bytes(), b"after")

    def test_large_directory_and_absent_source(self):
        files = {str(i): b"sample" for i in range(160)}
        files.update(self.files)
        self.target(files)
        (self.root/"large").unlink()
        part = self.inspect()
        self.assertGreater(part.metadata, 4096)
        self.assertEqual(len(self.ranges), 2)
        self.assertEqual(sum(b-a+1 for a,b in self.ranges), part.metadata)
        self.assertIn("large", [entry.filename for entry, offset in part.entries])

    def test_new_component_stays_full_download(self):
        part = self.inspect()
        choice = delta.select(dict(changed=['core','speech'], wanted=['core','speech'],
                                   size=len(self.blob)+5000), {'core': part})
        self.assertEqual(choice['fullComponents'], ['speech'])
        self.assertEqual(choice['size'], part.size+5000)
