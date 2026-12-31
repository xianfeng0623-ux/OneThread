"""Private, opt-in appendix. A browser must preview it before applying any changes."""
import hashlib
import json
import re

NAME = 'personal.dpapi'
LIMIT = 16 * 1024 * 1024
LISTS = frozenset('notes tasks minds bookmarks read dismissed liked topics collapsed userTrails journeys books milestones reminders follows newsRead forgotten'.split())
OBJECTS = frozenset('reviews versions inspections'.split())


def validate(state):
    if (not isinstance(state,dict) or set(state) != LISTS | OBJECTS | {'schema'}
            or state['schema'] != 1 or any(not isinstance(state[k],list) for k in LISTS)
            or any(not isinstance(state[k],dict) for k in OBJECTS)):
        raise ValueError('个人附卷格式不符，请从新版窗口重新创建')
    for item in state['reminders']:
        if not isinstance(item,dict) or item.get('notify') is not False or 'trayToken' in item:
            raise ValueError('个人附卷不能携带系统通知授权')
    return state


def encode(state):
    raw=json.dumps(validate(state),ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
    if len(raw)>LIMIT:
        raise ValueError('个人记录超过 16 MiB，请改用单独导出')
    return raw


def seal(folder,stamp,state):
    import win32crypt
    raw=encode(state)
    data=win32crypt.CryptProtectData(raw,'Qianxun personal appendix',entropy(stamp),None,None,1)
    (folder/NAME).write_bytes(data)
    return inspect(folder,stamp)[0]


def entropy(stamp):
    return ('Qianxun personal appendix v1/'+stamp).encode()


def inspect(folder,stamp):
    import win32crypt
    path=folder/NAME
    if (path.resolve()!=folder.resolve()/NAME or not path.is_file()
            or path.stat().st_size>LIMIT+65536):
        raise ValueError('无法读取个人附卷')
    data=path.read_bytes()
    try:
        raw=win32crypt.CryptUnprotectData(data,entropy(stamp),None,None,1)[1]
        state=validate(json.loads(raw))
    except Exception:
        raise ValueError('个人附卷损坏或 Windows 用户环境已变化，无法解密') from None
    return dict(digest=hashlib.sha256(data).hexdigest(),bytes=len(data),
                rows={k:len(state[k]) for k in sorted(LISTS | OBJECTS)}),state


def pending(engine,op,token):
    """Only the restored space may read its own staged appendix. Acknowledge after durable save."""
    folder=engine.root.parent
    with engine.lock,engine.con() as con:
        settings=dict(con.execute("select k,v from settings where k in ('restored-from','pending-appendix')"))
        stamp=settings.get('restored-from')
        receipt=settings.get('pending-appendix')
        if not receipt or not stamp or receipt!=token or not re.fullmatch('[a-f0-9]{64}',receipt):
            raise ValueError('没有匹配的待导入个人附卷，请刷新快照列表')
        meta,state=inspect(folder,stamp)
        if meta['digest']!=receipt:
            raise ValueError('个人附卷已变化，请重新恢复')
        if op=='preview-appendix':
            return dict(state=state,id=stamp,token=receipt)
        if op!='finish-appendix':
            raise ValueError('未知的附卷操作')
        # Keep the original verified snapshot for recovery. Drop only the staged copy.
        (folder/NAME).unlink()
        con.execute("delete from settings where k='pending-appendix'")
        return dict(done=True)
