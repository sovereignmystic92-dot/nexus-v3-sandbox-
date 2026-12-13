"""Synthetic separate-file CAS/reader fixture, NOT independent native authority."""
from contextlib import closing
from pathlib import Path
import sqlite3,json
from reader_fixture import reader
from nexus_sandbox.incremental_learning.checkpoint import CheckpointAuthority,CheckpointGuard,snapshot
from nexus_sandbox.incremental_learning.receipt_lifecycle import canonical
from nexus_sandbox.mutation_gateway.gateway import Gateway,RouteRegistry,digest

class FixtureAuthority:
 def __init__(self,path,binding,head):
  self.path=path;self.fail_read=False;self.lost_ack=False;self.cas_calls=0
  with closing(sqlite3.connect(path)) as db,db:
   db.execute('CREATE TABLE IF NOT EXISTS anchor(id TEXT PRIMARY KEY,version INTEGER,state TEXT)')
   db.execute('INSERT OR IGNORE INTO anchor VALUES(?,?,?)',(binding['ledger_id'],1,json.dumps(dict(binding=binding,head=head,generation=0,pending=None,completed=[]))))
 def read(self,id):
  if self.fail_read:raise OSError('synthetic authority unavailable')
  with closing(sqlite3.connect(self.path)) as db:r=db.execute('SELECT version,state FROM anchor WHERE id=?',(id,)).fetchone()
  return dict(version=r[0],state=json.loads(r[1]))
 def cas(self,id,version,state):
  self.cas_calls+=1
  with closing(sqlite3.connect(self.path)) as db,db:
   db.execute('BEGIN IMMEDIATE')
   if db.execute('UPDATE anchor SET version=?,state=? WHERE id=? AND version=?',(version+1,json.dumps(state),id,version)).rowcount!=1:raise PermissionError('synthetic CAS conflict')
  if self.lost_ack:raise OSError('synthetic CAS acknowledgment lost')

def setup_guard(f,gateway=None,target="learning:ledger",authority_name="authority.db"):
 f.g=gateway or Gateway(f.p.parent/'gateway.db',RouteRegistry({'learning.transition':'learning'}))
 f.target=target
 with closing(sqlite3.connect(f.g.path)) as db:r=db.execute('SELECT 1 FROM custody WHERE target=?',(f.target,)).fetchone()
 if not r:f.g.assign(f.target,'w','p',1)
 binding=dict(ledger_id='synthetic-ledger',target=f.target,worker='w',principal='p',epoch=1)
 with closing(sqlite3.connect(f.p)) as db:head=snapshot(db)
 f.authority=FixtureAuthority(f.p.parent/authority_name,binding,head)
 f.bad_readback=False;f.payloads={};f.review_allowed=True
 def review(q):return dict(binding=q,allowed=f.review_allowed,effective_reviewer=q['reviewer'],grant_ref=q['grant'])
 def evidence(q):return dict(binding=q,allowed=True,complete=True,grant_ref='synthetic-evidence-grant',evidence_closure_sha256='a'*64)
 def observe(op,target):
  with closing(sqlite3.connect(f.p)) as db:
   try:row=db.execute('SELECT receipt,mac FROM verified_lifecycle WHERE event=?',(op,)).fetchone()
   except sqlite3.Error:row=None
   head=snapshot(db)
  payload=f.payloads.get(op);ok=payload is not None and row==(canonical(payload['receipt']),payload['mac']) and not f.bad_readback
  return dict(operation=op,target=target,digest=digest(payload),terminal=ok,attributed=ok,provider_ref='fixture:'+op,ledger_id=binding['ledger_id'],ledger_head=head)
 f.guard=CheckpointGuard(path=f.p,gateway=f.g,binding=binding,
  authority=CheckpointAuthority(reader(f.authority.read,'learning_checkpoint_authority'),f.authority.cas),
  observe=reader(observe,'learning_checkpoint_readback'),reviewer_authority=reader(review,'learning_reviewer_authority'),
  evidence_authority=reader(evidence,'learning_evidence_authority'))
 return f.guard

def guarded_put(f,receipt,mac,fault=False,crash=None):
 from nexus_sandbox.incremental_learning.receipt_lifecycle import transition
 payload=dict(receipt=receipt,mac=mac);op=receipt['event'];f.payloads[op]=payload
 value=f.guard.recover();done=next((c for c in value['state']['completed'] if c['op']==op),None)
 if done is not None:
  if done['payload_sha256']!=digest(payload):raise ValueError('conflicting replay')
  return
 args=dict(op=op,target=f.target,worker='w',account='p',epoch=1,route='learning.transition',payload=payload,expected_digest=digest(payload))
 if crash is None:
  result=f.g.dispatch(**args,provider=lambda p:transition(f.p,receipt,mac,f.key,receipt,fault=fault,checkpoint=f.guard.bind(op,p)))
  f.g.reconcile(**{k:v for k,v in args.items() if k not in ('payload',)},observe=lambda *a:f.guard.observe(f.guard.bind(op,payload),f.guard.head()))
  return result
 def apply(db):
  db.execute('CREATE TABLE IF NOT EXISTS verified_lifecycle(event TEXT PRIMARY KEY, revision TEXT NOT NULL, action TEXT NOT NULL, receipt TEXT NOT NULL, mac TEXT NOT NULL)')
  db.execute('INSERT INTO verified_lifecycle VALUES(?,?,?,?,?)',(op,receipt['revision'],receipt['action'],canonical(receipt),mac))
 return f.g.dispatch(**args,provider=lambda p:f.guard.bind(op,p).apply(f.p,apply,crash))


def settle(f,op,payload,route='learning.transition'):
 f.g.reconcile(op=op,target=f.target,worker='w',account='p',epoch=1,route=route,expected_digest=digest(payload),
  observe=lambda *a:f.guard.observe(f.guard.bind(op,payload,route),f.guard.head()))
