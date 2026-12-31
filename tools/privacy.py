"""Fail closed, never include source lines or matched values in diagnostics."""
from pathlib import Path, PurePosixPath
import hashlib, os, re, subprocess, sys

ROOT=Path(__file__).resolve().parents[1]
DENY={'runtime','private','secrets','credentials','user data','local storage','session storage',
      'cookies','cookies.txt','login data','web data','history','local state','.git','.ssh','.aws',
      'agent-models.json','bili.local.json','personal.json','cookies.json','credentials.json',
      'auth.json','token.json','tokens.json','api-key','id_rsa','id_ed25519','.npmrc','.pypirc',
      '.netrc','.git-credentials','pyvenv.cfg','direct_url.json','__pycache__'}
EXT=re.compile(r'(?i)(?:\.env(?:\..*)?|.+\.(?:dpapi|session|sqlite3?|db|pfx|p12|key|pem|jks|kdbx|lnk|har|bak|log|tmp|pyo|pyc)(?:[.-].*)?)$')
PATTERNS={
 'provider token':rb'(?<![\w-])(?:gh[pousr]_[a-zA-Z0-9]{34,}|github_pat_\w{35,}|sk-[a-zA-Z0-9_-]{28,}|AIza[\w-]{35}|AKIA[A-Z0-9]{16})(?![\w-])',
 'private key':rb'-----BEGIN (?:RSA |EC |OPENSSH |ENCRYPTED )?PRIVATE KEY-----\s+[A-Za-z0-9+/]{24}',
 'inline credentials':rb'''(?i)(?:api[_-]?key|access[_-]?token|passwd|password|sessdata|bili_jct|client_secret|refresh_token)["']?\s*[:=]\s*["'][A-Za-z0-9/_+%=.-]{14,}["']''',
 'authorization':rb'(?i)(?:bearer\s+[a-z0-9_.+/=-]{24,}|https?://[^/\s:]+:[^/\s@]{5,}@)',
 'session':rb'(?i)(?:sessdata|bili_jct|sessionid|auth_token)=[\w%.-]{20,}',
 'personal path':rb'(?i)(?:[A-Z]:[\\/]+Users[\\/]+(?!Public[\\/])[^\\/\s]{2,}[\\/]|[/]Users/[^/\s]+/|[ED]:[\\/]+(?:Codex|DSH)[\\/])'
}
REGEX={k:re.compile(v) for k,v in PATTERNS.items()}
EXAMPLES={
    ('inline credentials', '66054145806ee4122c5e84add3322067d3075f16a6066814692489ae732a2953'),  # test_roam_handoff.py
    ('inline credentials', '1e08b9f0afd66a4e66e469f52954ae0d14916bbe866d01722fed5f397289de59'),  # test_source_profiles.py
    ('inline credentials', '3578352d09eef892009b81da16b2c4a82b31b5a5ea34644eb07cd9e3078ecaee'),  # vendor/dsh-search/core/program-install.mjs
    ('authorization', 'c280a9b9431806af46f0b00818f99d823529aa9dc04b0e8f407e7c00d1b16cce'),  # vendor/readers/python_socks-3.2.2.dist-info/METADATA
    ('inline credentials', '146cfda70538e8a59545f08cc85cd57e5c63ca1f35b0e8a8c31a8c99e3c94cdf'),  # vendor/readers/telethon/tl/functions/account.py
    ('inline credentials', '347d2b6b394d8685afcc1e0ca319cbd23b4d28ff63729416062f0dbb180f931f'),  # vendor/readers/telethon/tl/functions/auth.py
    ('inline credentials', 'a406cb6d835562980528306aa81bde70bcfae02adfbe4d8ea3aeaba77bb5135f'),  # vendor/readers/telethon/tl/functions/messages.py
    ('inline credentials', 'a046ecf381bebd23f57b32d7436890b4da4b06d5a19148f953366cc168ec0a38'),  # vendor/readers/telethon/tl/functions/payments.py
    ('authorization', 'b2fda11a5cab9671d4ba3f519529073b257d4383ca51f7b91b946f138ea495b4'),  # vendor/readers/urllib3/util/url.py
    ('authorization', 'd9ad761f9ea383519bceab80dfd258460a6f8e6309126ba14c39f77e7fd9551a'),  # vendor/readers/websocket/tests/test_url.py
}
PUBLIC_DEPENDENCIES={'memory/Lib/site-packages/certifi/cacert.pem': 'bb92c6ac31c92f4f553bffd6bf093db02c858c23e111b0b4df9bafa3fdbe00d1', 'memory/Lib/site-packages/grpc/_cython/_credentials/roots.pem': 'd05a298108cd749e707d1f85968909dafd35e3fbf32fd44fcfffabc3e1db6944', 'python/Lib/site-packages/certifi/cacert.pem': 'bb92c6ac31c92f4f553bffd6bf093db02c858c23e111b0b4df9bafa3fdbe00d1', 'cn-research/connectors/node_modules/undici/lib/web/cookies/constants.js': '85a24ae49eb5954e15363049bbc68967f01aae7260246daa3f49ad375429acb4', 'cn-research/connectors/node_modules/undici/lib/web/cookies/index.js': 'a50afdf4011c253e6e64b231a9914e7c516ce0352be9fe40ec60651fb2d7c4e8', 'cn-research/connectors/node_modules/undici/lib/web/cookies/parse.js': 'e944335c29c178fb565d330b6b2ff51ada12e36c408a5b42b886cb89d7f56b13', 'cn-research/connectors/node_modules/undici/lib/web/cookies/util.js': 'a753d4774e7f75a01cf846c00ab6d14f1438698502344883e1ffa83aceb74769'}
def check_path(name,source=None):
    p=PurePosixPath(name.replace('\\','/'))
    if source and (pin:=PUBLIC_DEPENDENCIES.get(p.as_posix().removeprefix('components/'))):
        if hashlib.sha256(source.read_bytes()).hexdigest()==pin:return
    if p.is_absolute() or not p.parts or any(x.lower() in DENY or x in ('..','.') or ':' in x or EXT.fullmatch(x) for x in p.parts):
        raise ValueError('private path')
def check(name,raw):
    check_path(name)
    if raw.startswith((b'\xff\xfe',b'\xfe\xff')):
        raw=raw.decode('utf16',errors='replace').encode()
    if b'\0' in raw[:8192]:return
    for tag,rx in REGEX.items():
        if rx.search(raw):
            # Known static examples or generated type hints. A one-byte change invalidates the exemption.
            if (tag, hashlib.sha256(raw.replace(b'\r\n',b'\n')).hexdigest()) in EXAMPLES:continue
            raise ValueError(tag)
def git(*args):
    return subprocess.check_output(['git',*args],cwd=ROOT)
def scan(staged=False):
    failed=0
    paths=git(*(['diff','--cached','--name-only','--diff-filter=ACMRT','-z'] if staged else ['ls-files','-z'])).decode().split('\0')
    stream=subprocess.Popen(['git','cat-file','--batch'],cwd=ROOT,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    try:
        for path in filter(None,paths):
            if '\n' in path or '\r' in path:raise ValueError('unsafe filename')
            stream.stdin.write(b':'+path.encode()+b'\n');stream.stdin.flush()
            header=stream.stdout.readline().split()
            if len(header)!=3 or header[1]!=b'blob':raise ValueError('invalid index')
            data=stream.stdout.read(int(header[-1]));stream.stdout.read(1)
            try:
                if path.startswith(('components/','.venvs/','.work/')) or (ROOT/path).is_symlink():raise ValueError('generated file/link')
                check(path,data)
            except ValueError as error:
                print(path,':',error);failed+=1
    finally:
        stream.stdin.close();stream.wait()
    if failed:raise SystemExit('Privacy check blocked '+str(failed)+' file(s)')
    print('Privacy rules passed for',len(paths)-1,'indexed files')
if __name__=='__main__':scan('--staged' in sys.argv)
