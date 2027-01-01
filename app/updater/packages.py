"""OneThread Windows update protocol. No browser, cookie store or credentials."""
from pathlib import Path, PureWindowsPath
import base64, hashlib, json, os, re, shutil, stat, zipfile
from urllib.parse import urlsplit
from urllib.request import build_opener, ProxyHandler, Request
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa

ORIGIN='https://github.com/xianfeng0623-ux/OneThread/releases'
OPTIONAL=('speech','memory','semantic','node')
REQUIRED=('core','engine','libraries','connectors')
MAX_FILE=2*1024**3
def version(value):
    if not isinstance(value,str) or not re.fullmatch(r'(?:0|[1-9]\d{0,4})(?:\.(?:0|[1-9]\d{0,4})){2}',value):
        raise ValueError('版本号无效')
    return tuple(map(int,value.split('.')))

def origin(value):
    url=urlsplit(value)
    if (url.scheme!='https' or not url.hostname or url.username!=None or url.password!=None
            or url.query or url.fragment or url.port not in (443,None) or '\\' in value or '..' in value
            or not re.fullmatch(r'https://[a-zA-Z0-9./:_-]{3,200}',value)):
        raise ValueError('只接受不带凭据、参数的 HTTPS 镜像地址')
    return value.rstrip('/')

def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()

def verify(envelope,public,channel):
    if not public:raise ValueError('此构建未配置发行公钥，已禁用自动安装')
    encoded=json.loads(envelope)
    binary=base64.b64decode(encoded['body'],validate=True)
    key=rsa.RSAPublicNumbers(65537,int.from_bytes(base64.b64decode(public,validate=True),'big')).public_key()
    if key.key_size<3072:raise ValueError('无效发行公钥')
    key.verify(base64.b64decode(encoded['signature'],validate=True),binary,padding.PKCS1v15(),hashes.SHA256())
    m=json.loads(binary)
    version(m['version'])
    if channel not in ('stable','beta') or m['channel']!=channel or m['app']!='OneThread' or m['schema']!=1:
        raise ValueError('发布通道或数据格式不兼容')
    if set(m['packages'])!=set(REQUIRED+OPTIONAL):raise ValueError('组件清单不完整')
    for item in [m['installer'],*m['packages'].values()]:
        if not (re.fullmatch('[a-f0-9]{64}',item['sha256']) and 0<item['size']<MAX_FILE and
                re.fullmatch('[A-Za-z0-9][A-Za-z0-9._-]+',item['name'])):raise ValueError('文件清单无效')
    return m

def safe_name(name):
    path=PureWindowsPath(name)
    if not name or path.as_posix()!=name or name=='.' or path.is_absolute() or path.drive or path.root or '..' in path.parts or ':' in name or '\\' in name or any(
        p.endswith((' ','.')) or PureWindowsPath(p).is_reserved() for p in path.parts):
        raise ValueError('非法组件路径')

def checked_path(base,name):
    safe_name(name)
    out=base/name
    if not out.resolve().is_relative_to(base.resolve()):raise ValueError('组件路径越界')
    return out

def remote(url,offset=0,end=None):
    headers={'Range':f'bytes={offset}-'} if offset else {}
    if end is not None:headers={"Range":f"bytes={offset}-{end}","Accept-Encoding":"identity"}
    response=build_opener(ProxyHandler({})).open(Request(url,headers=headers),timeout=45)
    if urlsplit(response.url).scheme!='https':
        response.close()
        raise ValueError('不允许非 HTTPS 下载')
    return response

def fetch(url,item,cache,progress=lambda *_:None,opener=remote):
    cache.mkdir(parents=True,exist_ok=True)
    dst=cache/item['sha256']
    part=dst.with_suffix('.part')
    size=item['size']
    if dst.is_file() and dst.stat().st_size==size and digest(dst)==item['sha256']:return dst
    offset=part.stat().st_size if part.is_file() else 0
    if offset>=size:offset=0
    with opener(url,offset) as resp:
        if resp.status==200:offset=0
        elif resp.status!=206 or not resp.headers.get('Content-Range','').startswith('bytes '+str(offset)+'-'):
            raise ValueError('下载范围无效')
        with part.open('ab' if offset else 'wb') as out:
            while chunk:=resp.read(512*1024):
                offset+=len(chunk)
                if offset>size:raise ValueError('下载过大')
                out.write(chunk)
                progress(offset,size)
    if offset!=size:raise ValueError('下载中断，可继续下载')
    if digest(part)!=item['sha256']:
        part.unlink()
        raise ValueError('文件校验失败，已拒绝安装')
    part.replace(dst)
    return dst

def unpack(archive,stage,item):
    if digest(archive)!=item['sha256']:raise ValueError('组件校验失败')
    files={}
    with zipfile.ZipFile(archive) as z:
        if sum(m.file_size for m in z.infolist())>4*MAX_FILE:raise ValueError('组件大小异常')
        for entry in z.infolist():
            name=entry.filename
            dest=checked_path(stage,name)
            if stat.S_ISLNK(entry.external_attr>>16) or entry.is_dir():raise ValueError('非法组件内容')
            dest.parent.mkdir(parents=True,exist_ok=True)
            with z.open(entry) as src,dest.open('xb') as dst:shutil.copyfileobj(src,dst,512*1024)
            files[name]=digest(dest)
    if not files:raise ValueError('空组件')
    return files

def plan(local,feed,enabled):
    if version(feed['version'])<version(local['version']):raise ValueError('拒绝降级')
    if not set(enabled)<=set(OPTIONAL):raise ValueError('未知组件')
    wanted=sorted(set(REQUIRED).union(enabled))
    changed=[k for k in wanted if local['packages'].get(k,{}).get('sha256')!=feed['packages'][k]['sha256']]
    return dict(wanted=wanted,changed=changed,removed=sorted(set(local['packages'])-set(wanted)),
                size=sum(feed['packages'][k]['size'] for k in changed))

def assemble(root,stage,local,feed,choice,cache,patches=None):
    from . import delta
    stage.mkdir()
    if (root/'.onethread-install').is_file():shutil.copyfile(root/'.onethread-install',stage/'.onethread-install')
    installed={k:feed[k] for k in ('version','channel','app','schema')}
    installed['packages']={}
    for k in choice['wanted']:
        item=feed['packages'][k]
        patch=(patches or {}).get(k)
        if patch and patch.item!=item:raise ValueError('文件计划与发行清单不一致')
        if k in choice['changed'] and not patch:
            files=unpack(cache/item['sha256'],stage,item)
        else:
            files=dict(patch.reuse if patch else local['packages'][k]['files'])
            for name,expected in files.items():
                src=checked_path(root,name)
                dst=checked_path(stage,name)
                dst.parent.mkdir(parents=True,exist_ok=True)
                with src.open('rb') as old,dst.open('xb') as new:shutil.copyfileobj(old,new,512*1024)
                if digest(dst)!=expected:raise ValueError('本机组件已改变，请用完整安装包修复')
            if patch:files.update(delta.expand(cache,patch,stage))
        if hashlib.sha256(canonical(files)).hexdigest()!=item['tree']:raise ValueError('组件文件清单不一致')
        installed['packages'][k]=dict(item,files=files)
    (stage/'installed.json').write_bytes(canonical(installed))
    for name in ('Uninstall.exe',):
        if (root/name).is_file():shutil.copyfile(root/name,stage/name)
    return installed
