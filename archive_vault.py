"""Verified local research snapshots. Never replace a live database."""
import contextlib
import datetime
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import shutil
import tempfile
import uuid

import model_bridge
import personal_snapshot as appendix

FILES = ("investigation/research.sqlite", "model-usage.sqlite")
REQUIRED = ({"jobs", "settings", "docs", "members"}, {"uses", "study_meter", "channels"})
VALID = re.compile(r"[0-9]{8}-[0-9]{6}-[0-9a-f]{10}")


def read_db(path):
    return contextlib.closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True,timeout=5))


def inspect_copy(path, required):
    with read_db(path) as con:
        con.execute("PRAGMA trusted_schema=OFF")
        if con.execute("PRAGMA quick_check").fetchall()!=[('ok',)]:
            raise ValueError("数据库自检未通过")
        tables={r[0] for r in con.execute("select name from sqlite_master where type='table'")}
        if not required<=tables:
            raise ValueError("快照缺少必要的数据表")
        counts={name:con.execute("select count(*) from "+name).fetchone()[0]
                for name in (required|{'roam','service_use'})&tables}
        if 'jobs' in required:
            if con.execute("select count(*) from jobs where json_valid(body)=0").fetchone()[0]:
                raise ValueError("研究记录损坏")
            counts["paused"]=con.execute("select count(*) from jobs where json_extract(body,'$.status')='paused'").fetchone()[0]
            counts["hold"]=con.execute("select count(*) from settings where k='global-pause'").fetchone()[0]
    with path.open('rb') as source:
        digest=hashlib.file_digest(source,'sha256').hexdigest()
    return {'digest':digest,'rows':counts,'bytes':path.stat().st_size}


def verify(folder):
    info=json.loads((folder/'snapshot.json').read_text(encoding='utf8'))
    if info.get('schema') not in (1,2) or info.get('id')!=folder.name:
        raise ValueError('快照标识不一致')
    paired=info['schema']==2
    if set(info['files'])!=set(FILES)|({appendix.NAME} if paired else set()) or paired!=(folder/appendix.NAME).exists():
        raise ValueError('快照文件清单不完整')
    if paired and appendix.inspect(folder,info['id'])[0]!=info['files'][appendix.NAME]:
        raise ValueError('个人附卷与清单不一致')
    for name,required in zip(FILES,REQUIRED):
        path=folder/name
        if any(Path(str(path)+suffix).exists() for suffix in ('-wal','-journal')):
            raise ValueError('快照存在未合并日志，请另选备份')
        if not path.resolve().is_relative_to(folder.resolve()) or inspect_copy(path,required)!=info['files'][name]:
            raise ValueError('快照与清单不符，请另选备份')
    return info


def sqlite_copy(source,dest):
    dest.parent.mkdir(exist_ok=True,parents=True)
    if dest.exists():raise FileExistsError(dest)
    with read_db(source) as src,contextlib.closing(sqlite3.connect(dest)) as db:
        src.backup(db)
        db.execute("pragma journal_mode=DELETE")


def create(root,sources,personal=None):
    root.mkdir(exist_ok=True,parents=True)
    now=datetime.datetime.now()
    stamp=now.strftime('%Y%m%d-%H%M%S-')+uuid.uuid4().hex[:10]
    info=dict(id=stamp,schema=1,created=now.isoformat(timespec='seconds'),files={})
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        folder=Path(tmp)/stamp
        for name,source,required in zip(FILES,sources,REQUIRED):
            sqlite_copy(source,folder/name)
            info['files'][name]=inspect_copy(folder/name,required)
        if personal is not None:
            info['schema']=2
            info['files'][appendix.NAME]=appendix.seal(folder,stamp,personal)
        (folder/'snapshot.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf8')
        verify(folder)
        folder.rename(root/stamp)
    return info


def restore_copy(folder,out):
    info=verify(folder)
    if out.exists():raise ValueError("恢复目录已存在")
    out.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage=Path(tmp)/'runtime'
        for name,required in zip(FILES,REQUIRED):
            # Snapshots were checkpointed on creation. Byte copies can be compared
            # against the original digest, including manual edits and old links.
            target=stage/name
            target.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(folder/name,target)
            if inspect_copy(target,required)!=info['files'][name]:
                raise ValueError("恢复内容与快照不一致")
        if info['schema']==2:
            shutil.copyfile(folder/appendix.NAME,stage/appendix.NAME)
            if appendix.inspect(stage,info['id'])[0]!=info['files'][appendix.NAME]:
                raise ValueError('个人附卷复制不完整')
        stage.rename(out)
    return info


def command(research,body):
    engine=research.engine
    base=engine.root.parent
    root=base/'research-backups'
    op=body.get('op')
    if root.resolve()!=base.resolve()/'research-backups':raise ValueError('快照目录无效')
    if op in ('preview-appendix','finish-appendix'):
        return appendix.pending(engine,op,body.get('token'))
    if op=='list':
        ids=sorted((f.name for f in root.iterdir() if VALID.fullmatch(f.name) and f.is_dir()),reverse=True) if root.exists() else []
        with engine.con() as con:
            pending=con.execute("select v from settings where k='pending-appendix'").fetchone()
        return dict(path=str(root),ids=ids,pending=pending[0] if pending else '')
    if op in ('create','create-paired'):
        personal=appendix.validate(body.get('personal')) if op=='create-paired' else None
        with engine.lock,model_bridge.LOCK:
            if not research.paused or engine.busy or any(not f.done() for f in engine.live.values()) or model_bridge._active_calls and any(model_bridge._active_calls.values()):
                raise ValueError('请先全局暂停，等待正在执行的请求结束再备份')
            info=create(root,[engine.db,model_bridge.LEDGER],personal)
        return dict(path=str(root/info['id']),info=info)
    key=body.get('id')
    if not isinstance(key,str) or not VALID.fullmatch(key):raise ValueError('无效快照')
    folder=root/key
    if folder.resolve().parent!=root.resolve():raise ValueError('快照不在本机备份目录')
    if op=='verify':return dict(path=str(folder),info=verify(folder))
    if op=='restore-space':
        return restore_space(folder,body.get('name'),base)
    if op=='restore':
        target=base/'recovered'/(key+'-'+uuid.uuid4().hex[:8])
        return dict(path=str(target),info=restore_copy(folder,target))
    raise ValueError('未知的快照操作')


def clear_role_grants(board):
    changed=False
    for book in board.get('roles',{}).values():
        if book.pop('lastReuse',None) is not None:changed=True
        for record in book.get('memory',[]):
            if record.pop('reuse',None) is not None:changed=True
    return changed


def restore_space(folder,name,base):
    """Restore into a new, paused local space. No profile, collector or model grant transfers."""
    import knowledge_spaces as spaces
    if base.resolve()!=spaces.runtime.resolve():raise ValueError('请从快照所属空间恢复')
    parent=spaces.BASE/'spaces'
    if parent.resolve()!=spaces.BASE.resolve()/'spaces':raise ValueError('无效的空间目录')
    parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        stage=Path(tmp)/'runtime'
        info=restore_copy(folder,stage)
        target=stage/FILES[0]
        with contextlib.closing(sqlite3.connect(target)) as con,con:
            con.execute('pragma trusted_schema=OFF')
            if con.execute("select 1 from sqlite_master where type='trigger'").fetchone():
                raise ValueError('快照含有不支持的自动写入规则')
            if con.execute("select 1 from members m left join docs d on m.doc=d.id where d.id is null limit 1").fetchone():
                raise ValueError('快照缺少关联原文，请检查其他版本')
            for key,body in con.execute('select id,body from jobs').fetchall():
                job=json.loads(body)
                if not isinstance(job,dict) or job.get('id')!=key or not all(k in job for k in ('cfg','topic','status','findings')):
                    raise ValueError('课题记录格式不完整')
                if clear_role_grants(job.get('team') or {}):
                    con.execute('update jobs set body=? where id=?',(json.dumps(job,ensure_ascii=False),key))
            for key,text in con.execute("select k,v from settings where k like 'crew:%'").fetchall():
                board=json.loads(text)
                if clear_role_grants(board):
                    con.execute('update settings set v=? where k=?',(json.dumps(board,ensure_ascii=False),key))
            con.execute("delete from settings where k='pending-appendix'")
            if info['schema']==2:
                con.execute("insert into settings values('pending-appendix',?)",(info['files'][appendix.NAME]['digest'],))
            con.execute("insert or replace into settings values('global-pause','1')")
            con.execute("insert or replace into settings values('restored-from',?)",(info['id'],))
        audit=inspect_copy(target,REQUIRED[0])['rows']
        if not audit['hold'] or any(audit[k]!=v for k,v in info['files'][FILES[0]]['rows'].items()
                                    if k not in ('hold','settings')):
            raise ValueError('恢复后校验失败')
        created=spaces.register(name,prepared=stage)
    return dict(space=created,info=info,path=str(parent/created['id']))
