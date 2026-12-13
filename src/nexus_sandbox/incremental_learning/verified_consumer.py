"""Advisory-only consumer; never uses legacy lifecycle state."""
from contextlib import closing
import sqlite3,json,hashlib,hmac
from .receipt_lifecycle import sign

def select(path, revision, scope, key, *, checkpoint=None):
    if not isinstance(key,bytes) or not key or not scope: return 'held'
    try:
        from .checkpoint import required
        required(checkpoint,path)
        with closing(sqlite3.connect(path)) as db, db:
            db.execute('BEGIN')
            checkpoint.validate(path,db=db)
            row=db.execute('SELECT payload FROM revisions WHERE digest=?',(revision,)).fetchone()
            if not row or hashlib.sha256(row[0].encode()).hexdigest()!=revision: return 'held'
            if db.execute('SELECT 1 FROM revisions WHERE parent=?',(revision,)).fetchone(): return 'held'
            rows=db.execute('SELECT event,action,receipt,mac FROM verified_lifecycle WHERE revision=? ORDER BY rowid',(revision,)).fetchall()
            actions=[]
            for event,action,raw,mac in rows:
                r=json.loads(raw)
                if set(r)!=set('event revision action reviewer grant evidence scope evaluation'.split()) or not all(type(v) is str and v for v in r.values()): return 'held'
                if (r['event'],r['revision'],r['action'],r['scope'])!=(event,revision,action,scope) or not hmac.compare_digest(sign(r,key),mac): return 'held'
                checkpoint.review(r)
                actions.append(action)
            evidence=checkpoint.evidence(r) if actions==['approve'] else None
            checkpoint.validate(path,db=db)
            if actions==['approve']:
                checkpoint.review(r)
                if checkpoint.evidence(r)!=evidence:return 'held'
                checkpoint.review(r)
            return 'advisory_candidate' if actions==['approve'] else 'held'
    except (sqlite3.Error,ValueError,TypeError,KeyError,PermissionError): return 'held'
