"""Per-space Windows reminder schedule. Never stores text, evidence or account data."""
import re
import sqlite3
import time
from contextlib import closing
from pathlib import Path


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch('[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', value):
        raise ValueError('提醒标识无效')
    return value


class Schedule:
    def __init__(self, root):
        self.path = Path(root) / 'tray-reminders.sqlite3'

    def _db(self):
        db = sqlite3.connect(self.path, timeout=3)
        db.execute('CREATE TABLE IF NOT EXISTS clients(client TEXT PRIMARY KEY, revision INTEGER NOT NULL)')
        db.execute('''CREATE TABLE IF NOT EXISTS schedule(
            client TEXT, token TEXT, due INTEGER NOT NULL, sent INTEGER, retry INTEGER,
            PRIMARY KEY(client,token))''')
        return db

    def sync(self, body):
        client = identifier(body.get('client'))
        rev = body.get('revision')
        items = body.get('items')
        if type(rev) is not int or not 0 < rev < 2**53 or not isinstance(items, list) or len(items) > 1000:
            raise ValueError('请核对提醒版本和数量')
        desired = {}
        for item in items:
            if not isinstance(item, dict):
                raise ValueError('提醒格式无效')
            token = identifier(item.get('token'))
            due = item.get('due')
            if token in desired or type(due) is not int or not 0 < due < 253402300800:
                raise ValueError('提醒编号重复或时间无效')
            desired[token] = due
        with closing(self._db()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            old = db.execute('SELECT revision FROM clients WHERE client=?', (client,)).fetchone()
            existing = dict(db.execute('SELECT token,due FROM schedule WHERE client=?', (client,)))
            if old and (old[0] > rev or old[0] == rev and existing != desired):
                raise ValueError('提醒刚刚在别处更新，请刷新后核对')
            if not old or old[0] != rev:
                db.execute('INSERT OR REPLACE INTO clients VALUES(?,?)', (client, rev))
                db.executemany('DELETE FROM schedule WHERE client=? AND token=?',
                               ((client,t) for t in existing if t not in desired))
                db.executemany('INSERT OR REPLACE INTO schedule(client,token,due) VALUES(?,?,?)',
                               ((client,t,d) for t,d in desired.items() if existing.get(t) != d))
            return {t:dict(sent=s, retry=r) for t,s,r in db.execute(
                'SELECT token,sent,retry FROM schedule WHERE client=?', (client,))}

    def tick(self, notify, now=None):
        if not self.path.exists():
            return 0
        now = int(time.time()) if now is None else now
        with closing(self._db()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            rows = db.execute('''SELECT client,token FROM schedule
                WHERE due<=? AND sent IS NULL AND (retry IS NULL OR retry<=?)''', (now, now)).fetchall()
            if not rows:
                return 0
            # Keep cancellation serialized with the Windows handoff. One balloon after a sleep.
            try:
                notify(len(rows))
            except Exception:
                db.executemany('UPDATE schedule SET retry=? WHERE client=? AND token=?',
                               ((now+60,c,t) for c,t in rows))
                return 0
            db.executemany('UPDATE schedule SET sent=?,retry=NULL WHERE client=? AND token=?',
                           ((now,c,t) for c,t in rows))
            return len(rows)
