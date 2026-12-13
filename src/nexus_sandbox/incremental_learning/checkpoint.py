"""Host-bound checkpoint enforcement over the unchanged Nexus mutation gateway.

Authority MUST live outside the ledger/gateway rollback domain. No authority,
credential, remote CAS or exclusive custody is created by this module. Synthetic
separate-database authority fixtures are not production rollback protection.
"""
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
import json,sqlite3,re
from ..evidence_reader import require_reader
from ..mutation_gateway.gateway import transaction,digest

class CheckpointHeld(PermissionError):pass

def snapshot(db,tables=('revisions','verified_lifecycle')):
    state={}
    for table in tables:
        if not table.replace('_','').isalnum():raise CheckpointHeld('Invalid snapshot table')
        columns=[r[1] for r in db.execute('PRAGMA table_info('+table+')')]
        rows=[] if not columns else [list(r) for r in db.execute('SELECT * FROM '+table)]
        rows.sort(key=lambda r:json.dumps(r,sort_keys=True,allow_nan=False))
        state[table]=dict(columns=columns,rows=rows)
    return digest(state)

class CheckpointAuthority:
    def __init__(self,read,compare_exchange):
        require_reader(read,'learning_checkpoint_authority')
        if not callable(compare_exchange):raise CheckpointHeld('Existing conditional authority port required')
        self.reader,self.advance=read,compare_exchange
    def read(self,ledger_id):
        try:value=self.reader(ledger_id)
        except Exception:raise CheckpointHeld('Independent checkpoint authority unavailable') from None
        if (type(value) is not dict or set(value)!={'version','state'}
                or type(value['version']) is not int or value['version']<1):raise CheckpointHeld('Authority unavailable')
        return value
    def cas(self,ledger_id,old,state):
        try:self.advance(ledger_id,old['version'],json.loads(json.dumps(state)))
        except Exception:pass  # Reconcile lost acknowledgment by independent read; never resend.
        actual=self.read(ledger_id)
        if actual!={'version':old['version']+1,'state':state}:raise CheckpointHeld('Authority CAS/readback uncertain')
        return actual

class CheckpointGuard:
    def __init__(self,*,path,gateway,binding,authority,observe,source_pins=None,reviewer_authority=None,evidence_authority=None):
        if (type(authority) is not CheckpointAuthority or set(binding)!={'ledger_id','target','worker','principal','epoch'}
                or any(type(binding[k]) is not str or not binding[k] for k in ('ledger_id','target','worker','principal'))
                or type(binding['epoch']) is not int or binding['epoch']<1):raise CheckpointHeld('Exact host checkpoint binding required')
        require_reader(observe,'learning_checkpoint_readback')
        if observe.principal==binding['principal']:raise CheckpointHeld('Independent checkpoint reader required')
        self.path=str(Path(path).resolve());self.gateway=gateway
        self.binding=json.loads(json.dumps(binding));self.authority,self.reader=authority,observe
        self.reviewer_authority=reviewer_authority
        self.evidence_authority=evidence_authority
        self.source_pins={str(Path(p).resolve()):h for p,h in (source_pins or {}).items()}
    def evidence(self,receipt):
        """Host resolves current access to the exact revision's whole evidence closure.

        No approval HMAC, retained selection string or source flag grants access.
        Provision only an existing authenticated authority; no default is supplied.
        """
        require_reader(self.evidence_authority,'learning_evidence_authority')
        request=dict(binding=self.binding,receipt_sha256=digest(receipt),
                     revision=receipt['revision'],scope=receipt['scope'],evidence=receipt['evidence'])
        try:grant=self.evidence_authority(request)
        except Exception:raise CheckpointHeld('Current evidence authority unavailable') from None
        if (type(grant) is not dict or grant.get('binding')!=request or grant.get('allowed') is not True
                or grant.get('complete') is not True or type(grant.get('grant_ref')) is not str
                or not grant['grant_ref'].strip() or type(grant.get('evidence_closure_sha256')) is not str
                or re.fullmatch('[0-9a-f]{64}',grant['evidence_closure_sha256']) is None
                or self.evidence_authority.principal==self.binding['principal']):
            raise CheckpointHeld('Evidence unavailable, restricted or incompletely bound')
        # Fence local custody after authenticated policy I/O; not remote policy CAS.
        with transaction(self.gateway.path) as db:
            custody=db.execute('SELECT worker,account,epoch FROM custody WHERE target=?',(self.binding['target'],)).fetchone()
            if custody!=(self.binding['worker'],self.binding['principal'],self.binding['epoch']):
                raise CheckpointHeld('Custody changed during evidence authorization')
        return grant
    def review(self,receipt):
        # A retained HMAC/grant label is not current reviewer authorization.
        require_reader(self.reviewer_authority,'learning_reviewer_authority')
        request=dict(binding=self.binding,receipt_sha256=digest(receipt),reviewer=receipt['reviewer'],
                     grant=receipt['grant'],scope=receipt['scope'],revision=receipt['revision'],
                     operation=receipt['event'],action=receipt['action'])
        try:grant=self.reviewer_authority(request)
        except Exception:raise CheckpointHeld('Current reviewer authority unavailable') from None
        if (type(grant) is not dict or grant.get('binding')!=request or grant.get('allowed') is not True
                or grant.get('effective_reviewer')!=receipt['reviewer']
                or grant.get('grant_ref')!=receipt['grant'] or not grant.get('grant_ref')
                or self.reviewer_authority.principal==self.binding['principal']
                or grant.get('effective_reviewer')==self.binding['principal']):
            raise CheckpointHeld('Reviewer authority revoked or rebound')
        return grant
    def _effect_review(self,bound):
        with closing(sqlite3.connect(Path(self.path).as_uri()+'?mode=ro',uri=True)) as db:
            row=None
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='verified_lifecycle'").fetchone():
                row=db.execute('SELECT receipt,mac FROM verified_lifecycle WHERE event=?',(bound.op,)).fetchone()
        if row is not None:
            receipt=json.loads(row[0])
            if digest(dict(receipt=receipt,mac=row[1]))!=bound.payload_sha256:
                raise CheckpointHeld('Lifecycle effect payload changed')
            self.review(receipt)
    def head(self):
        with closing(sqlite3.connect(Path(self.path).as_uri()+'?mode=ro',uri=True)) as db:
            db.execute('BEGIN');return snapshot(db)
    def _authority(self,active=None,unsettled=False):
        value=self.authority.read(self.binding['ledger_id']);s=value['state']
        if (type(s) is not dict or set(s)!={'binding','head','generation','pending','completed'}
                or s['binding']!=self.binding or type(s['generation']) is not int or s['generation']<0
                or type(s['completed']) is not list or len(s['completed'])!=s['generation']):
            raise CheckpointHeld('Checkpoint identity/generation mismatch')
        def sha(value):return type(value) is str and re.fullmatch('[0-9a-f]{64}',value) is not None
        if not sha(s['head']):raise CheckpointHeld('Invalid checkpoint head')
        for c in s['completed']:
            if (type(c) is not dict or set(c)!={'op','payload_sha256','gateway_binding','head','provider_ref'}
                    or type(c['op']) is not str or not c['op'] or type(c['provider_ref']) is not str or not c['provider_ref']
                    or any(not sha(c[k]) for k in ('payload_sha256','gateway_binding','head'))):
                raise CheckpointHeld('Invalid completed checkpoint operation')
        pending=s['pending']
        if pending is not None and (type(pending) is not dict
                or set(pending)!={'op','payload_sha256','gateway_binding','before','after'}
                or type(pending['op']) is not str or not pending['op']
                or any(not sha(pending[k]) for k in ('payload_sha256','gateway_binding','before','after'))
                or pending['before']!=s['head'] or pending['op'] in {c['op'] for c in s['completed']}):
            raise CheckpointHeld('Invalid pending checkpoint operation')
        seen=set()
        with transaction(self.gateway.path) as db:
            custody=db.execute('SELECT worker,account,epoch FROM custody WHERE target=?',(self.binding['target'],)).fetchone()
            if custody!=(self.binding['worker'],self.binding['principal'],self.binding['epoch']):raise CheckpointHeld('Checkpoint custody changed')
            for c in s['completed']:
                if c['op'] in seen:raise CheckpointHeld('Duplicate checkpoint operation')
                seen.add(c['op']);r=db.execute('SELECT target,binding,state FROM ops WHERE id=?',(c['op'],)).fetchone()
                if r is None or r[:2]!=(self.binding['target'],c['gateway_binding']) or r[2] not in ('UNCERTAIN','VERIFIED'):
                    raise CheckpointHeld('Gateway rollback or operation mismatch')
                if r[2]=='UNCERTAIN' and not unsettled:raise CheckpointHeld('Gateway completion not independently reconciled')
            allowed=seen|({active} if active is not None else set())|({pending['op']} if pending is not None else set())
            unknown=db.execute("SELECT id FROM ops WHERE target=? AND state='UNCERTAIN'",(self.binding['target'],)).fetchall()
            if any(r[0] not in allowed for r in unknown):raise CheckpointHeld('Uncheckpointed uncertain operation requires review')
        return value
    def validate(self,path=None,db=None,*,active=None,unsettled=False):
        if path is not None and str(Path(path).resolve())!=self.path:raise CheckpointHeld('Wrong checkpoint ledger')
        value=self._authority(active=active,unsettled=unsettled);s=value['state']
        if s['pending'] is not None:raise CheckpointHeld('Interrupted checkpoint requires reconciliation')
        if s['head']!=(snapshot(db) if db is not None else self.head()):raise CheckpointHeld('Ledger rollback/tamper detected')
        return value
    def validate_source(self,path,db,active=None):
        self.validate(active=active,unsettled=active is not None)
        pin=self.source_pins.get(str(Path(path).resolve()))
        if pin is None or snapshot(db,('metadata','nodes','claim_confidence','edges','edge_types'))!=pin:
            raise CheckpointHeld('Mandatory source checkpoint missing/changed')
    def bind(self,op,payload,route='learning.transition'):
        expected=digest([self.binding['target'],self.binding['worker'],self.binding['principal'],self.binding['epoch'],route,digest(payload)])
        return BoundCheckpoint(self,op,digest(payload),expected)
    def _reservation(self,bound):
        with transaction(self.gateway.path) as db:
            row=db.execute('SELECT target,binding,state FROM ops WHERE id=?',(bound.op,)).fetchone()
        if row!=(self.binding['target'],bound.gateway_binding,'UNCERTAIN'):raise CheckpointHeld('Original gateway reservation required')
    def observe(self,bound,head):
        self._effect_review(bound)
        try:e=self.reader(bound.op,self.binding['target'])
        except Exception:raise CheckpointHeld('Independent effect readback unavailable') from None
        if (type(e) is not dict or e.get('operation')!=bound.op or e.get('target')!=self.binding['target']
                or e.get('digest')!=bound.payload_sha256 or e.get('ledger_id')!=self.binding['ledger_id']
                or e.get('ledger_head')!=head or e.get('terminal') is not True or e.get('attributed') is not True
                or type(e.get('provider_ref')) is not str or not e['provider_ref']):
            raise CheckpointHeld('Independent effect readback mismatch')
        self._effect_review(bound)
        # Linearize attribution after external I/O, like current native bindings.
        with transaction(self.gateway.path) as db:
            db.execute('BEGIN IMMEDIATE')
            custody=db.execute('SELECT worker,account,epoch FROM custody WHERE target=?',(self.binding['target'],)).fetchone()
            row=db.execute('SELECT target,binding,state FROM ops WHERE id=?',(bound.op,)).fetchone()
            if (custody!=(self.binding['worker'],self.binding['principal'],self.binding['epoch'])
                    or row is None or row[:2]!=(self.binding['target'],bound.gateway_binding)
                    or row[2] not in ('UNCERTAIN','VERIFIED')):
                raise CheckpointHeld('Custody/operation changed during effect readback')
        return e
    def _finish(self,value,pending):
        e=self.observe(BoundCheckpoint(self,pending['op'],pending['payload_sha256'],pending['gateway_binding']),pending['after'])
        s=value['state'];new=dict(s,head=pending['after'],generation=s['generation']+1,pending=None,
            completed=s['completed']+[dict(op=pending['op'],payload_sha256=pending['payload_sha256'],
                gateway_binding=pending['gateway_binding'],head=pending['after'],provider_ref=e['provider_ref'])])
        return self.authority.cas(self.binding['ledger_id'],value,new)
    def recover(self):
        value=self._authority(unsettled=True);pending=value['state']['pending']
        if pending is None:return self.validate(unsettled=True)
        bound=BoundCheckpoint(self,pending['op'],pending['payload_sha256'],pending['gateway_binding'])
        self._reservation(bound)
        if self.head()!=pending['after']:raise CheckpointHeld('Uncommitted/rolled-back checkpoint requires reviewed recovery')
        return self._finish(value,pending)  # Read/conditional receipt only, never reapply mutation.
    def apply(self,bound,fn,fault=None,reviewer_receipt=None):
        if type(bound) is not BoundCheckpoint or bound.guard is not self:raise CheckpointHeld('Host-bound operation required')
        if reviewer_receipt is not None:self.review(reviewer_receipt)
        value=self.validate(active=bound.op,unsettled=True);self._reservation(bound)
        if any(c['op']==bound.op for c in value['state']['completed']):raise CheckpointHeld('Consumed checkpoint operation')
        with transaction(self.path) as db:
            db.execute('PRAGMA foreign_keys=ON')
            db.execute('BEGIN IMMEDIATE')
            if snapshot(db)!=value['state']['head']:raise CheckpointHeld('Concurrent ledger change')
            result=fn(db);after=snapshot(db)
            if after==value['state']['head']:raise CheckpointHeld('No new effect; reconcile original operation')
            pending=dict(op=bound.op,payload_sha256=bound.payload_sha256,gateway_binding=bound.gateway_binding,
                         before=value['state']['head'],after=after)
            value=self.authority.cas(self.binding['ledger_id'],value,dict(value['state'],pending=pending))
            if reviewer_receipt is not None:self.review(reviewer_receipt)
            if fault is not None:fault('before_commit')
            db.commit()
        if fault is not None:fault('after_commit')
        if reviewer_receipt is not None:self.review(reviewer_receipt)
        self._finish(value,pending);self.validate(unsettled=True)
        return result

@dataclass(frozen=True)
class BoundCheckpoint:
    guard: CheckpointGuard
    op: str
    payload_sha256: str
    gateway_binding: str
    def apply(self,path,fn,fault=None,reviewer_receipt=None):
        if str(Path(path).resolve())!=self.guard.path:raise CheckpointHeld('Wrong mutation ledger')
        return self.guard.apply(self,fn,fault,reviewer_receipt)

def required(checkpoint,path):
    if type(checkpoint) is not CheckpointGuard:raise CheckpointHeld('Mandatory independent checkpoint required')
    return checkpoint.validate(path)


def required_source(checkpoint,path,db):
    if type(checkpoint) is BoundCheckpoint:
        checkpoint.guard._reservation(checkpoint)
        checkpoint.guard.validate_source(path,db,active=checkpoint.op)
    elif type(checkpoint) is CheckpointGuard:checkpoint.validate_source(path,db)
    else:raise CheckpointHeld('Mandatory source checkpoint required')
