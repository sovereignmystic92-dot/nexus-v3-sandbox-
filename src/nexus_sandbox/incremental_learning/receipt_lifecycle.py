"""Local reference only. Shared test key is not independent authority."""
from contextlib import closing
import sqlite3,json,hashlib,hmac

def canonical(x): return json.dumps(x,sort_keys=True,separators=(',',':'))
def sign(receipt,key): return hmac.new(key,canonical(receipt).encode(),hashlib.sha256).hexdigest()
def transition(path,receipt,mac,key,expected, fault=False, *, checkpoint=None):
    if not key or receipt != expected or not hmac.compare_digest(sign(receipt,key),mac): raise ValueError('receipt denied')
    if set(receipt)!=set('event revision action reviewer grant evidence scope evaluation'.split()) or not all(type(v) is str and v for v in receipt.values()): raise ValueError('invalid receipt')
    e,r,a=(receipt[k] for k in ('event','revision','action'))
    from .checkpoint import BoundCheckpoint,CheckpointHeld
    if type(checkpoint) is not BoundCheckpoint:raise CheckpointHeld("Mandatory bound checkpoint required")
    if checkpoint.op!=e or checkpoint!=checkpoint.guard.bind(e,dict(receipt=receipt,mac=mac),'learning.transition'):
        raise CheckpointHeld('Receipt/operation substitution denied')
    def apply(db):
        db.execute('CREATE TABLE IF NOT EXISTS verified_lifecycle(event TEXT PRIMARY KEY, revision TEXT NOT NULL, action TEXT NOT NULL, receipt TEXT NOT NULL, mac TEXT NOT NULL)')
        old=db.execute('SELECT receipt,mac FROM verified_lifecycle WHERE event=?',(e,)).fetchone()
        raw=canonical(receipt)
        if old:
            if old!=(raw,mac): raise ValueError('conflict')
            return
        row=db.execute('SELECT payload FROM revisions WHERE digest=?',(r,)).fetchone()
        if not row or hashlib.sha256(row[0].encode()).hexdigest()!=r: raise ValueError('revision denied')
        if db.execute('SELECT 1 FROM revisions WHERE parent=?',(r,)).fetchone(): raise ValueError('superseded')
        prior=db.execute('SELECT action FROM verified_lifecycle WHERE revision=? ORDER BY rowid DESC LIMIT 1',(r,)).fetchone()
        if not ((a=='approve' and prior is None) or (a=='suspend' and prior==('approve',))): raise ValueError('transition denied')
        db.execute('INSERT INTO verified_lifecycle VALUES(?,?,?,?,?)',(e,r,a,raw,mac))
        if fault: raise RuntimeError('injected precommit failure')
    return checkpoint.apply(path,apply,reviewer_receipt=receipt)
def state(path,r,key,*,checkpoint=None):
    from .checkpoint import required
    try:required(checkpoint,path)
    except PermissionError:return "held"
    with closing(sqlite3.connect(path)) as db, db:
        if db.execute('SELECT 1 FROM revisions WHERE parent=?',(r,)).fetchone(): return 'superseded'
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='verified_lifecycle'").fetchone(): return 'provisional'
        row=db.execute('SELECT action,receipt,mac FROM verified_lifecycle WHERE revision=? ORDER BY rowid DESC LIMIT 1',(r,)).fetchone()
        if not row: return 'provisional'
        a,raw,mac=row; receipt=json.loads(raw)
        if receipt['revision']!=r or receipt['action']!=a or not hmac.compare_digest(sign(receipt,key),mac): return 'held'
        try:checkpoint.review(receipt)
        except PermissionError:return 'held'
        return a
