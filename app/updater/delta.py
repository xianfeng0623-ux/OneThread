"""Sparse reads of the normal release ZIPs. No extra asset or source version required.

ZIP CRC and length are only hints for reusing a file. The release signature
authenticates the complete sorted path -> SHA256 tree, checked after staging.
"""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import io
import stat
import struct
import threading
import zipfile
import zlib

from . import packages as pkg

MAX_INDEX = 16 * 1024**2
CHUNK = 512 * 1024


@dataclass
class Patch:
    item: dict
    url: str
    reuse: dict
    entries: list
    removed: int
    metadata: int

    @property
    def size(self):
        return sum(info.compress_size for info, _ in self.entries)


def read_range(url, first, last, size):
    response = pkg.remote(url, first, last)
    if (response.status != 206 or
            response.headers.get('Content-Range') != f'bytes {first}-{last}/{size}' or
            response.headers.get('Content-Encoding', 'identity') != 'identity'):
        response.close()
        raise ValueError('发行源不支持精确范围下载')
    return response


def directory(url, item):
    """Only accept the flat, seekable ZIP32 format written by delivery.compress."""
    size = item['size']
    start = max(0, size - 4096)
    with read_range(url, start, size-1, size) as resp:
        tail = resp.read(size-start+1)
    if len(tail) != size-start or len(tail) < 22:
        raise ValueError('组件目录不完整')
    magic, disk, other, n, count, length, offset, comment = struct.unpack('<4s4H2IH', tail[-22:])
    if (magic != b'PK\x05\x06' or disk or other or n != count or not 0 < n < 65535
            or not 0 < length <= MAX_INDEX or comment or offset+length+22 != size):
        raise ValueError('组件目录格式无效')
    if offset < start:
        with read_range(url, offset, start-1, size) as resp:
            tail = resp.read(start-offset+1) + tail
        if len(tail) != size-offset:
            raise ValueError('组件目录中断')
        start = offset
    # ZipFile subtracts the missing prefix from all header offsets.
    with zipfile.ZipFile(io.BytesIO(tail)) as z:
        entries = z.infolist()
    if len(entries) != count or sum(i.file_size for i in entries) > 4*pkg.MAX_FILE:
        raise ValueError('组件目录大小异常')
    seen = set()
    pos = 0
    result = []
    for i in entries:
        if (i.header_offset + start != pos or i.extra or i.flag_bits & ~0x800
                or i.compress_type not in (zipfile.ZIP_DEFLATED, zipfile.ZIP_STORED)
                or i.file_size >= pkg.MAX_FILE or i.is_dir() or stat.S_ISLNK(i.external_attr >> 16)
                or i.orig_filename != i.filename or i.filename.casefold() in seen):
            raise ValueError('不兼容的组件条目')
        pkg.safe_name(i.filename)
        seen.add(i.filename.casefold())
        first = pos + 30 + len(i.filename.encode('utf8' if i.flag_bits else 'ascii'))
        pos = first + i.compress_size
        result.append((i, first))
    if pos != offset:
        raise ValueError('组件文件范围异常')
    return result, len(tail)


def reusable(path, info):
    try:
        if path.stat().st_size != info.file_size:
            return False
        crc = 0
        with path.open('rb') as src:
            while buf := src.read(CHUNK):
                crc = zlib.crc32(buf, crc)
        return crc == info.CRC
    except OSError:
        return False


def inspect(root, local, item, url):
    entries, metadata = directory(url, item)
    reuse, changed = {}, []
    files = local['files']
    for info, offset in entries:
        name = info.filename
        if name in files and reusable(pkg.checked_path(root, name), info):
            reuse[name] = files[name]
        else:
            changed.append((info, offset))
    removed = len(files.keys() - {i.filename for i, _ in entries})
    return Patch(item, url, reuse, changed, removed, metadata)


def select(choice, patches):
    selected = {k: patches[k] for k in choice['changed'] if k in patches}
    if selected:
        choice.update(
            size=choice['size'] - sum(p.item['size'] - p.size for p in selected.values()),
            fileCount=sum(len(p.entries) for p in selected.values()),
            deletedCount=sum(p.removed for p in selected.values()),
            indexBytes=sum(p.metadata for p in patches.values()),
            fullComponents=[k for k in choice['changed'] if k not in selected])
    return choice


def part_path(cache, patch, first):
    return cache / (patch.item['sha256'] + '.' + str(first) + '.chunk')


def download(cache, patch, progress):
    """Persist a compressed range per changed file. Resume interrupted files."""
    cache.mkdir(parents=True, exist_ok=True)
    lock = threading.Lock()
    done = 0
    total = patch.size

    def retrieve(entry):
        nonlocal done
        info, first = entry
        dest = part_path(cache, patch, first)
        length = info.compress_size
        have = dest.stat().st_size if dest.is_file() else 0
        if have > length:
            have = 0
        with lock:
            done += have
            progress(done, total)
        if not length:
            dest.write_bytes(b'')
        elif have < length:
            with read_range(patch.url, first+have, first+length-1, patch.item['size']) as src:
                with dest.open('ab' if have else 'wb') as dst:
                    while buf := src.read(min(CHUNK, length-have+1)):
                        have += len(buf)
                        if have > length:
                            raise ValueError('下载超出文件范围')
                        dst.write(buf)
                        with lock:
                            done += len(buf)
                            progress(done, total)
            if have != length:
                raise ValueError('下载中断，可继续下载')
    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(retrieve, patch.entries))


def expand(cache, patch, stage):
    files = {}
    for info, first in patch.entries:
        dest = pkg.checked_path(stage, info.filename)
        dest.parent.mkdir(parents=True, exist_ok=True)
        part = part_path(cache, patch, first)
        try:
            with part.open('rb') as src, dest.open('xb') as dst:
                with zipfile.ZipExtFile(src, 'r', info) as stream:
                    while buf := stream.read(CHUNK):
                        dst.write(buf)
                    if dst.tell() != info.file_size:
                        raise ValueError('解压长度不一致')
        except (zipfile.BadZipFile, EOFError, zlib.error, ValueError):
            part.unlink(missing_ok=True)
            raise
        files[info.filename] = pkg.digest(dest)
    return files
