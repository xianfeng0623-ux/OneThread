"""A separate process, loopback origin and native Edge profile for each space.

Only the local space directory and revocable, user-selected reading grants are
shared. No worker receives a switch command for somebody else's running task.
"""
import contextlib
import datetime
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import uuid
import install_layout as layout

ROOT = Path(__file__).resolve().parent
BASE = layout.DATA
REGISTRY = BASE/'spaces.sqlite'
DEV_SLOT = int(os.getenv('ONETHREAD_DEV_SLOT','0')) if not layout.RELEASE else 0
if not 0<=DEV_SLOT<=79:raise ValueError('Invalid dev slot')
MAIN = {'id':'personal','name':'个人空间','port':18741+DEV_SLOT}
PREVIEW = {'id':'preview','name':'体验空间','port':29300}
HOME = {'id':'home','name':'个人空间','port':49100 if layout.CHANNEL=='beta' else 39300}
PRIMARY = HOME if layout.RELEASE else MAIN
preview = False
active = PRIMARY.copy()
runtime = BASE


@contextlib.contextmanager
def catalog():
    REGISTRY.parent.mkdir(exist_ok=True,parents=True)
    with contextlib.closing(sqlite3.connect(REGISTRY,timeout=6)) as db,db:
        db.row_factory=sqlite3.Row
        db.execute('CREATE TABLE IF NOT EXISTS spaces(id TEXT PRIMARY KEY,name TEXT UNIQUE,port INTEGER UNIQUE)')
        db.execute('INSERT OR IGNORE INTO spaces VALUES(:id,:name,:port)',PREVIEW if preview else PRIMARY)
        db.execute('CREATE TABLE IF NOT EXISTS grants(id TEXT PRIMARY KEY,owner TEXT,recipient TEXT,created TEXT,subject TEXT,body TEXT,revoked TEXT)')
        db.execute('CREATE TABLE IF NOT EXISTS permissions(owner TEXT,capability TEXT,PRIMARY KEY(owner,capability))')
        yield db


def ports():
    if layout.CHANNEL=='beta':return range(49101,51000)
    if preview:return range(29301,39300)
    if DEV_SLOT:return range(51000+DEV_SLOT*100,51100+DEV_SLOT*100)
    return range(39301,49000) if layout.RELEASE else range(19300,29300)


def lookup(key):
    primary=PREVIEW if preview else PRIMARY
    if key==primary['id']:return primary.copy()
    if not isinstance(key,str) or not re.fullmatch('[a-f0-9]{32}',key):raise ValueError('无效的空间编号')
    with catalog() as db:
        row=db.execute('SELECT * FROM spaces WHERE id=?',(key,)).fetchone()
    if not row or row['port'] not in ports():raise ValueError('未找到该空间')
    return dict(row)


def allowed(name):
    if active['id']=='personal':return True
    with catalog() as db:
        return bool(db.execute('SELECT 1 FROM permissions WHERE owner=? AND capability=?',(active['id'],name)).fetchone())


def entry_key(key):
    if preview and key!=PREVIEW['id']:return 'preview_'+key
    return key


def select_desktop(key):
    """The preview has its own space registry, grants, ports and browser profiles."""
    global preview,BASE,REGISTRY
    if not layout.RELEASE and (key=='preview' or key.startswith('preview_')):
        if not preview:
            preview=True
            BASE=BASE/'preview'
            REGISTRY=BASE/'spaces.sqlite'
        key=key.removeprefix('preview_')
    select(key)


def select(key):
    """Called once before starting the desktop server, never by an HTTP request."""
    global active,runtime
    active=lookup(key)
    for k in list(os.environ):
        if k.upper().startswith(('REDDIT_', 'YOUTUBE_', 'TELEGRAM_', 'BILI_', 'GITHUB_', 'OPENAI_', 'QQ_', 'CN_DATA','VINE_QQ_', 'ZHIHU_', 'BOCHA_', 'GH_', 'AWS_', 'ANTHROPIC_', 'OT_SIGN_')):
            os.environ.pop(k,None)
    if active==MAIN:
        runtime=BASE
        return
    runtime=BASE/'spaces'/active['id']
    if runtime.resolve()!=BASE.resolve()/'spaces'/active['id']:
        raise ValueError('空间路径无效')
    runtime.mkdir(parents=True,exist_ok=True)
    import agent_models, model_bridge, source_accounts, web_search, build, chat_media
    model_bridge.LEDGER=runtime/'model-usage.sqlite'
    agent_models.FILE=runtime/'agent-models.json'
    agent_models.LEGACY=runtime/'legacy-disabled.dpapi'
    source_accounts.FILE=runtime/'source-accounts.dpapi'
    web_search.FILE=runtime/'web-search.dpapi'
    build.DB=runtime/'local-collection.sqlite3'
    chat_media.OCR_TEMP=runtime/'chat-ocr'
    for k in list(os.environ):
        if k.upper().startswith(('REDDIT_', 'YOUTUBE_', 'TELEGRAM_', 'BILI_', 'GITHUB_', 'OPENAI_', 'QQ_', 'CN_DATA', 'VINE_QQ_')):
            os.environ.pop(k,None)


def open_space(key):
    row=lookup(key)
    # Never obtain program paths, arguments, credentials or ports from the caller.
    return subprocess.Popen(layout.desktop_command(entry_key(row['id'])),
        cwd=ROOT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),
        stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)


def register(name,prepared=None):
    """Publish an already checked copy only after it has a private directory."""
    if not isinstance(name,str) or not 1<=len(name.strip())<=32 or re.search(r'[\x00-\x1f<>]',name):
        raise ValueError('空间名称请使用 1 至 32 个普通字符')
    key=uuid.uuid4().hex
    target=BASE/'spaces'/key
    moved=False
    try:
        with catalog() as db:
            port=max(ports().start,db.execute('SELECT max(port)+1 FROM spaces').fetchone()[0])
            if port not in ports():raise ValueError('没有独立空间端口可用')
            try:db.execute('INSERT INTO spaces VALUES(?,?,?)',(key,name.strip(),port))
            except sqlite3.IntegrityError:raise ValueError('已经有同名空间') from None
            if prepared is not None:
                if target.resolve()!=BASE.resolve()/'spaces'/key or target.exists():
                    raise ValueError('空间路径无效')
                prepared.rename(target)
                moved=True
    except Exception:
        if moved and not prepared.exists():target.rename(prepared)
        raise
    return dict(id=key,name=name.strip())


def command(body):
    op=body.get('op')
    me=active['id']
    if op=='open':
        open_space(body.get('id'))
        return {'started':True}
    if op=='sources':
        if me=='personal' or type(body.get('allow')) is not bool:raise ValueError('无法修改本空间的采集授权')
        with catalog() as db:
            if body['allow']:
                db.execute('INSERT OR IGNORE INTO permissions VALUES(?,?)',(me,'collector'))
            else:
                db.execute('DELETE FROM permissions WHERE owner=? AND capability=?',(me,'collector'))
    elif op=='create':
        register(body.get('name'))
    elif op=='share':
        import memory_bridge
        recipient=lookup(body.get('id'))['id']
        title,content=body.get('subject'),body.get('text')
        if recipient==me or not all(memory_bridge.safe(v) for v in (title,content)) or len(title)>160 or len(content)>12000:
            raise ValueError('请检查目标、标题、正文长度并移除疑似凭据')
        with catalog() as db:
            db.execute('INSERT INTO grants VALUES(?,?,?,?,?,?,NULL)',(uuid.uuid4().hex,me,recipient,
                datetime.datetime.now().isoformat(timespec='seconds'),title,content))
    elif op=='revoke':
        with catalog() as db:
            updated=db.execute("""UPDATE grants SET revoked=?,body=NULL,subject=NULL
                WHERE owner=? AND id=? AND revoked IS NULL""",(datetime.datetime.now().isoformat(timespec='seconds'),me,body.get('id')))
            if not updated.rowcount:raise ValueError('没有可撤销的分享')
    elif op=='read':
        with catalog() as db:
            row=db.execute('SELECT * FROM grants WHERE id=? AND (owner=? OR recipient=?) AND revoked IS NULL',(body.get('id'),me,me)).fetchone()
            if not row:raise ValueError('共享已撤销或不属于当前空间')
            return dict(row)
    elif op!='list':raise ValueError('未知的空间操作')
    with catalog() as db:
        spaces=[dict(r) for r in db.execute('SELECT id,name FROM spaces ORDER BY port')]
        grants=[dict(r) for r in db.execute('''SELECT id,subject,owner,recipient,created,revoked FROM grants
            WHERE owner=? OR (recipient=? AND revoked IS NULL) ORDER BY created DESC''',(me,me))]
    return dict(current=me,spaces=spaces,grants=grants,collector=allowed('collector'))
