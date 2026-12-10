"""Offline reference only; trusted host supplies custody and provider callback."""
import sqlite3, hashlib, json
from contextlib import contextmanager

@contextmanager
def transaction(path):
    db = sqlite3.connect(path)
    try:
        with db:
            yield db
    finally:
        db.close()

ROUTES={'host.create','host.update','adapter.create','adapter.update','orchestrator.create'}
# Host-configured registry; workers cannot register routes through dispatch.
FORGE_ROUTES=frozenset({'forge.ingest','forge.revise','forge.rebuild','forge.relationship'})
class RouteRegistry:
    def __init__(self, mapping):
        self._mapping=tuple(sorted(mapping.items()))
    def allows(self, route, target):
        namespace=dict(self._mapping).get(route)
        return namespace is not None and target.startswith(namespace+':') and bool(target.split(':',1)[1])

def digest(payload):
    return hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':')).encode()).hexdigest()
class Gateway:
    def __init__(self,path,registry=None):
        self.path=path
        self.registry=registry
        with transaction(path) as db:
            db.execute('CREATE TABLE IF NOT EXISTS custody(target TEXT PRIMARY KEY, worker TEXT, account TEXT, epoch INTEGER)')
            db.execute('CREATE TABLE IF NOT EXISTS ops(id TEXT PRIMARY KEY,target TEXT, binding TEXT,state TEXT)')
    def assign(self,target,worker,account,epoch):
        # Test fixture / trusted authority only, not a public worker API.
        with transaction(self.path) as db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute("SELECT 1 FROM ops WHERE target=? AND state='UNCERTAIN'",(target,)).fetchone(): raise PermissionError('unresolved')
            old=db.execute('SELECT epoch FROM custody WHERE target=?',(target,)).fetchone()
            if old and epoch<=old[0]: raise PermissionError('stale epoch')
            db.execute('INSERT OR REPLACE INTO custody VALUES(?,?,?,?)',(target,worker,account,epoch))
    def dispatch(self,*,op,target,worker,account,epoch,route,payload,expected_digest,provider):
        if not self.allowed(route,target) or digest(payload)!=expected_digest: raise PermissionError('binding')
        binding=digest([target,worker,account,epoch,route,expected_digest])
        with transaction(self.path) as db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT worker,account,epoch FROM custody WHERE target=?',(target,)).fetchone()!=(worker,account,epoch): raise PermissionError('custody')
            if db.execute('SELECT 1 FROM ops WHERE id=? OR (target=? AND state=\'UNCERTAIN\')',(op,target)).fetchone(): raise PermissionError('replay or unresolved')
            db.execute('INSERT INTO ops VALUES(?,?,?,?)',(op,target,binding,'UNCERTAIN'))
        return provider(payload) # remains uncertain even after reply until trusted readback
    def allowed(self,route,target):
        return self.registry.allows(route,target) if self.registry is not None else route in ROUTES
    def state(self,op):
        with transaction(self.path) as db:
            return db.execute('SELECT state FROM ops WHERE id=?',(op,)).fetchone()
    def reconcile(self, *, op, target, worker, account, epoch, route, expected_digest, observe):
        # Trusted host only. observe must independently establish terminal dispatch
        # and exact effect attribution, not merely matching destination content.
        binding=digest([target,worker,account,epoch,route,expected_digest])
        with transaction(self.path) as db:
            row=db.execute('SELECT target,binding,state FROM ops WHERE id=?',(op,)).fetchone()
        if row!=(target,binding,'UNCERTAIN'): raise PermissionError('operation binding')
        if not self.allowed(route,target): raise PermissionError("route binding")
        evidence=observe(op,target)
        if not isinstance(evidence,dict) or evidence.get('terminal') is not True or evidence.get('attributed') is not True or evidence.get('operation')!=op or evidence.get('target')!=target or evidence.get('digest')!=expected_digest or not isinstance(evidence.get('provider_ref'),str) or not evidence['provider_ref'].strip():
            raise PermissionError('insufficient readback')
        with transaction(self.path) as db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT worker,account,epoch FROM custody WHERE target=?',(target,)).fetchone()!=(worker,account,epoch): raise PermissionError('custody')
            db.execute('CREATE TABLE IF NOT EXISTS evidence(op TEXT PRIMARY KEY, receipt TEXT NOT NULL)')
            if db.execute("UPDATE ops SET state='VERIFIED' WHERE id=? AND target=? AND binding=? AND state='UNCERTAIN'",(op,target,binding)).rowcount!=1: raise PermissionError('already reconciled')
            db.execute('INSERT INTO evidence VALUES (?,?)',(op,json.dumps(evidence,sort_keys=True)))
