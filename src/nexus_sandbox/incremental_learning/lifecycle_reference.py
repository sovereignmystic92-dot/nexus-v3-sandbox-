"""Disposable reference only; never authorizes operational use."""
from contextlib import closing
import sqlite3, json, hashlib

def transition(path, event, revision, action, reviewed=False):
    if action not in ('approve','suspend') or type(reviewed) is not bool: raise ValueError('invalid event')
    raw=json.dumps([revision,action,reviewed])
    with closing(sqlite3.connect(path)) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS lifecycle(event TEXT PRIMARY KEY, revision TEXT, action TEXT, raw TEXT)')
        db.execute('BEGIN IMMEDIATE')
        old=db.execute('SELECT raw FROM lifecycle WHERE event=?',(event,)).fetchone()
        if old:
            if old[0]!=raw: raise ValueError('conflict')
            return
        row=db.execute('SELECT subject,payload FROM revisions WHERE digest=?',(revision,)).fetchone()
        if not row or hashlib.sha256(row[1].encode()).hexdigest()!=revision: raise ValueError('invalid revision')
        if db.execute('SELECT 1 FROM revisions WHERE parent=?',(revision,)).fetchone(): raise ValueError('superseded')
        prior=db.execute('SELECT action FROM lifecycle WHERE revision=? ORDER BY rowid DESC LIMIT 1',(revision,)).fetchone()
        if action=='approve' and (not reviewed or prior): raise ValueError('approval held')
        if action=='suspend' and prior!=('approve',): raise ValueError('not active')
        db.execute('INSERT INTO lifecycle VALUES(?,?,?,?)',(event,revision,action,raw))

def state(path, revision):
    with closing(sqlite3.connect(path)) as db, db:
        if db.execute('SELECT 1 FROM revisions WHERE parent=?',(revision,)).fetchone(): return 'superseded'
        row=db.execute('SELECT action FROM lifecycle WHERE revision=? ORDER BY rowid DESC LIMIT 1',(revision,)).fetchone()
        return row[0] if row else 'provisional'
