"""Offline DR extension of the recovered gateway; no live connector installed.

The journal must be trusted, durable and exclusively provisioned. SQLite is a
local coordinator, not Notion CAS or remote fencing. Live use remains held until
credential exclusivity, provider identity and independent readback are proven.
"""
import hashlib
import json
from .gateway import digest, transaction

FIELDS = frozenset(('id', 'name', 'content', 'version', 'archived', 'dependencies',
                    'owner', 'default_assignee', 'parent', 'inherit_permissions',
                    'created_at', 'updated_at'))


def _records(raw):
    def pairs(items):
        out = {}
        for k, v in items:
            if k in out:
                raise ValueError('Duplicate JSON key')
            out[k] = v
        return out
    if type(raw) is not bytes:
        raise ValueError('Exact UTF-8 bytes required')
    rows = json.loads(raw.decode('utf-8'), object_pairs_hook=pairs,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
    if type(rows) is not list or not rows:
        raise ValueError('Nonempty record array required')
    ids = set()
    for row in rows:
        if type(row) is not dict or set(row) != FIELDS:
            raise ValueError('Lossless twelve-field envelope required')
        if (type(row['id']) is not str or not row['id'] or row['id'] in ids
                or type(row['version']) is not int or row['version'] < 1
                or type(row['archived']) is not bool
                or type(row['inherit_permissions']) is not bool
                or type(row['content']) is not str
                or type(row['dependencies']) is not list):
            raise ValueError('Invalid or duplicate record')
        ids.add(row['id'])
    return rows


class RecoveryBatches:
    def __init__(self, host, resource, alias):
        self.host, self.g, self.resource, self.alias = host, host.g, resource, alias
        self.target = resource.key()
        with transaction(self.g.path) as db:
            db.execute('CREATE TABLE IF NOT EXISTS dr_batches '
                       '(op TEXT PRIMARY KEY, target TEXT, binding TEXT, raw BLOB, state TEXT)')
            db.execute('CREATE TABLE IF NOT EXISTS dr_checkpoints '
                       '(target TEXT PRIMARY KEY, checkpoint TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS dr_ids '
                       '(target TEXT, source_id TEXT, version INTEGER, PRIMARY KEY(target,source_id))')
            db.execute('CREATE TABLE IF NOT EXISTS dr_receipts '
                       '(op TEXT PRIMARY KEY, receipt TEXT NOT NULL)')

    def stage(self, *, op, batch_id, previous, cursor, raw, count, epoch):
        rows = _records(raw)
        worker, principal = self.host.principal()
        if (type(count) is not int or count != len(rows)
                or any(type(x) is not str or not x for x in (op, batch_id, cursor))
                or type(previous) is not str or type(epoch) is not int):
            raise ValueError('Exact batch binding required')
        binding = dict(batch_id=batch_id, previous=previous, cursor=cursor,
                       destination=self.target, worker=worker, principal=principal,
                       epoch=epoch, records=[[r['id'], r['version']] for r in rows],
                       payload_sha256=hashlib.sha256(raw).hexdigest(), count=count)
        payload = dict(binding=binding, raw_utf8=raw.decode('utf-8'))
        # Intent and active-batch reservation are durable before host dispatch.
        with transaction(self.g.path) as db:
            db.execute('BEGIN IMMEDIATE')
            cp = db.execute('SELECT checkpoint FROM dr_checkpoints WHERE target=?',
                            (self.target,)).fetchone()
            if (cp[0] if cp else '') != previous:
                raise PermissionError('Predecessor mismatch')
            if db.execute("SELECT 1 FROM dr_batches WHERE target=? AND state!='ACCEPTED'",
                          (self.target,)).fetchone():
                raise PermissionError('Active batch requires reconciliation')
            if db.execute('SELECT worker,account,epoch FROM custody WHERE target=?',
                          (self.target,)).fetchone() != (worker, principal, epoch):
                raise PermissionError('Custody mismatch')
            for row in rows:
                if db.execute('SELECT 1 FROM dr_ids WHERE target=? AND source_id=?',
                              (self.target, row['id'])).fetchone():
                    raise PermissionError('Previously accepted source ID')
            db.execute('INSERT INTO dr_batches VALUES(?,?,?,?,?)',
                       (op, self.target, json.dumps(payload, sort_keys=True), raw, 'STAGED'))
        # An interruption here holds the staged batch; do not restage/retry it.
        self.host.authorize(op, self.resource, worker, principal, epoch, 'recovery.append', payload)

    def _load(self, op):
        with transaction(self.g.path) as db:
            row = db.execute('SELECT target,binding,raw,state FROM dr_batches WHERE op=?',
                             (op,)).fetchone()
        if row is None or row[0] != self.target:
            raise PermissionError('Unknown batch/destination')
        return json.loads(row[1]), row[2], row[3]

    def dispatch(self, op):
        payload, raw, state = self._load(op)
        with transaction(self.g.path) as db:
            if db.execute("UPDATE dr_batches SET state='DISPATCHED' WHERE op=? AND state='STAGED'",
                          (op,)).rowcount != 1:
                raise PermissionError('No retry after dispatch')
        try:
            return self.host.dispatch(op=op, target=self.alias,
                                     epoch=payload['binding']['epoch'],
                                     route='recovery.append', payload=payload)
        except BaseException:
            with transaction(self.g.path) as db:
                db.execute("UPDATE dr_batches SET state='UNCERTAIN' WHERE op=?", (op,))
            raise

    def verify(self, op, observe):
        try:
            return self._verify(op, observe)
        except BaseException:
            with transaction(self.g.path) as db:
                db.execute("UPDATE dr_batches SET state='UNCERTAIN' WHERE op=? AND state IN ('DISPATCHED','UNCERTAIN')", (op,))
            raise

    def _verify(self, op, observe):
        payload, raw, state = self._load(op)
        if state not in ('DISPATCHED', 'UNCERTAIN', 'VERIFIED'):
            raise PermissionError('Batch not dispatched')
        # Trusted independent reader must establish terminal, attributable effect.
        evidence = observe(op, self.target)
        if (type(evidence) is not dict or evidence.get('raw') != raw
                or evidence.get('previous') != payload['binding']['previous']):
            raise PermissionError('Partial or conflicting readback')
        gateway_evidence = {k: v for k, v in evidence.items() if k not in ('raw', 'previous')}
        b = payload['binding']
        if self.g.state(op) == ('UNCERTAIN',):
            self.g.reconcile(op=op, target=self.target, worker=b['worker'],
                             account=b['principal'], epoch=b['epoch'], route='recovery.append',
                             expected_digest=digest(payload), observe=lambda *a: gateway_evidence)
        # Handle interruption after gateway verification without sending again.
        with transaction(self.g.path) as db:
            saved = db.execute('SELECT receipt FROM evidence WHERE op=?', (op,)).fetchone()
            if (self.g.state(op) != ('VERIFIED',) or saved is None
                    or json.loads(saved[0]) != gateway_evidence):
                raise PermissionError('Readback does not match gateway receipt')
            db.execute("UPDATE dr_batches SET state='VERIFIED' WHERE op=?", (op,))

    def accept(self, op):
        payload, raw, state = self._load(op)
        b = payload['binding']
        with transaction(self.g.path) as db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT state FROM dr_batches WHERE op=?', (op,)).fetchone() != ('VERIFIED',):
                raise PermissionError('Verified batch required; no repeated advancement')
            cp = db.execute('SELECT checkpoint FROM dr_checkpoints WHERE target=?',
                            (self.target,)).fetchone()
            if (cp[0] if cp else '') != b['previous']:
                raise PermissionError('Checkpoint changed')
            if db.execute('SELECT worker,account,epoch FROM custody WHERE target=?',
                          (self.target,)).fetchone() != (b['worker'], b['principal'], b['epoch']):
                raise PermissionError('Custody changed')
            for record in _records(raw):
                db.execute('INSERT INTO dr_ids VALUES(?,?,?)',
                           (self.target, record['id'], record['version']))
            db.execute('INSERT OR REPLACE INTO dr_checkpoints VALUES(?,?)',
                       (self.target, b['batch_id']))
            db.execute('INSERT INTO dr_receipts VALUES(?,?)', (op, json.dumps(b, sort_keys=True)))
            db.execute("UPDATE dr_batches SET state='ACCEPTED' WHERE op=?", (op,))
        return b['batch_id']
