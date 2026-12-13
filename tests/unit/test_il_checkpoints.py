"""Synthetic rollback/CAS/native-port controls; not production acceptance."""
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import unittest,sqlite3,json,shutil,sys,subprocess,os
import test_il_acceptance as acceptance
from il_fixtures import setup_guard,guarded_put,settle
from reader_fixture import reader
from nexus_sandbox.incremental_learning.checkpoint import CheckpointHeld,snapshot
from nexus_sandbox.incremental_learning.receipt_lifecycle import transition,sign,canonical
from nexus_sandbox.incremental_learning.verified_consumer import select
from nexus_sandbox.incremental_learning.gateway_adapter import LearningAdapter
from nexus_sandbox.mutation_gateway.gateway import Gateway,RouteRegistry,digest
from nexus_sandbox.mutation_gateway.secure_host import SecureHost,Resource

def operational(f):
 resource=Resource('forge','synthetic-il','ledger')
 g=Gateway(f.p.parent/'operational-gateway.db',RouteRegistry({'learning.transition':'forge'}))
 setup_guard(f,g,resource.key(),'operational-authority.db')
 jobs={'a':dict(alias='ledger',receipt=f.a,mac=sign(f.a,f.key))}
 f.payloads={op:dict(receipt=j['receipt'],mac=j['mac']) for op,j in jobs.items()}
 holder={}
 host=SecureHost(g,lambda alias:resource if alias=='ledger' else None,lambda:('w','p'),lambda *a:holder['adapter'].provider(*a))
 for op,j in jobs.items():host.authorize(op,resource,'w','p',1,'learning.transition',f.payloads[op])
 adapter=LearningAdapter(secure_host=host,guard=f.guard,key=f.key,jobs=jobs);holder['adapter']=adapter
 return adapter

class Checkpoints(unittest.TestCase):
 def setUp(self):
  self.f=acceptance.Acceptance();self.f.setUp();self.addCleanup(self.f.doCleanups)
 def backup(self,path,name):
  p=self.f.p.parent/name
  with closing(sqlite3.connect(path)) as src,closing(sqlite3.connect(p)) as dst:src.backup(dst)
  return p
 def test_missing_checkpoint_never_approves_or_mutates(self):
  f=self.f
  with self.assertRaises(PermissionError):transition(f.p,f.a,sign(f.a,f.key),f.key,f.a)
  self.assertEqual(select(f.p,f.r,'test',f.key),'held')
 def test_ledger_rollback_detected_before_advisory_use(self):
  f=self.f;old=self.backup(f.p,'old-ledger.db');f.put();shutil.copyfile(old,f.p)
  self.assertEqual(f.get(),'held')
  with self.assertRaises(PermissionError):f.guard.validate()
 def test_gateway_database_rollback_detected(self):
  f=self.f;old=self.backup(f.g.path,'old-gateway.db');f.put();shutil.copyfile(old,f.g.path)
  with self.assertRaises(PermissionError):f.guard.validate()
  self.assertEqual(f.get(),'held')
 def test_precommit_interruption_never_resets_or_retries(self):
  f=self.f
  def fault(stage):
   if stage=='before_commit':raise RuntimeError('interruption after pending checkpoint')
  with self.assertRaises(RuntimeError):guarded_put(f,f.a,sign(f.a,f.key),crash=fault)
  before=f.authority.read('synthetic-ledger')
  for _ in range(2):
   with self.assertRaises(PermissionError):f.guard.recover()
  self.assertEqual(before,f.authority.read('synthetic-ledger'));self.assertEqual(f.get(),'held')
 def test_postcommit_interruption_finalizes_without_second_effect(self):
  f=self.f
  def fault(stage):
   if stage=='after_commit':raise RuntimeError('lost ack after commit')
  with self.assertRaises(RuntimeError):guarded_put(f,f.a,sign(f.a,f.key),crash=fault)
  self.assertEqual(f.get(),'held');f.guard.recover();f.guard.recover()
  self.assertEqual(f.get(),'held');settle(f,'a',f.payloads['a']);self.assertEqual(f.get(),'advisory_candidate')
  with closing(sqlite3.connect(f.p)) as db:self.assertEqual(db.execute('SELECT count(*) FROM verified_lifecycle').fetchone(),(1,))
  self.assertEqual(f.authority.read('synthetic-ledger')['state']['generation'],1)
 def test_bad_independent_readback_holds_committed_state(self):
  f=self.f;f.bad_readback=True
  with self.assertRaises(PermissionError):f.put()
  self.assertEqual(f.get(),'held')
  with self.assertRaises(PermissionError):f.guard.recover()
  f.bad_readback=False;f.guard.recover();settle(f,'a',f.payloads['a']);self.assertEqual(f.get(),'advisory_candidate')
 def test_lost_checkpoint_ack_reconciles_by_read_only(self):
  f=self.f;f.authority.lost_ack=True;f.put();self.assertEqual(f.get(),'advisory_candidate')
  self.assertEqual(f.authority.cas_calls,2);self.assertEqual(f.authority.read('synthetic-ledger')['state']['generation'],1)
 def test_authority_outage_fails_closed_before_dispatch(self):
  f=self.f;a=operational(f);f.authority.fail_read=True
  with self.assertRaises((PermissionError,OSError)):a.execute('a')
  self.assertIsNone(f.g.state('a'));self.assertEqual(f.get(),'held')
 def test_operational_adapter_exact_replay_one_effect(self):
  f=self.f;a=operational(f);first=a.execute('a');second=a.execute('a');self.assertEqual(first,second)
  self.assertEqual(f.authority.read('synthetic-ledger')['state']['generation'],1)
  self.assertEqual(first['publication'],'HELD_EXISTING_GATES')
 def test_competing_exact_workers_never_duplicate(self):
  f=self.f;a=operational(f)
  def run(_):
   try:return a.execute('a')
   except PermissionError:return 'held'
  with ThreadPoolExecutor(2) as pool:list(pool.map(run,range(2)))
  self.assertEqual(a.execute('a')['status'],'VERIFIED_ADVISORY_TRANSITION')
  with closing(sqlite3.connect(f.p)) as db:self.assertEqual(db.execute('SELECT count(*) FROM verified_lifecycle').fetchone(),(1,))
  self.assertEqual(f.authority.read('synthetic-ledger')['state']['generation'],1)
 def test_changed_principal_and_destination_denied(self):
  f=self.f;a=operational(f);a.host.principal=lambda:('other','p')
  with self.assertRaises(PermissionError):a.execute('a')
  self.assertIsNone(f.g.state('a'))
 def test_cas_conflict_never_commits_ledger(self):
  f=self.f;f.guard.authority.advance=lambda *a:(_ for _ in ()).throw(PermissionError('CAS conflict'))
  with self.assertRaises(PermissionError):f.put()
  self.assertEqual(f.get(),'held');self.assertEqual(f.authority.read('synthetic-ledger')['state']['generation'],0)
 def test_replayed_event_with_changed_payload_rejected(self):
  f=self.f;f.put();changed=dict(f.a,evidence='changed')
  with self.assertRaises(ValueError):guarded_put(f,changed,sign(changed,f.key))
  self.assertEqual(f.authority.read('synthetic-ledger')['state']['generation'],1)
 def test_supporting_graph_requires_external_source_pin(self):
  from nexus_sandbox.incremental_learning.nexus_confidence_retrieval import retrieve
  f=self.f;graph=f.p.parent/'graph.db'
  with closing(sqlite3.connect(graph)) as db,db:
   db.executescript('CREATE TABLE nodes(key TEXT,fact_id TEXT,evidence TEXT,claim TEXT);CREATE TABLE claim_confidence(key TEXT,factual_confidence TEXT,checkpoint_sha256 TEXT);CREATE TABLE metadata(key TEXT,value TEXT);CREATE TABLE edges(a TEXT,b TEXT,status TEXT);CREATE TABLE edge_types(a TEXT,b TEXT,kind TEXT,review_state TEXT,revision INTEGER);')
   db.execute('INSERT INTO nodes VALUES(?,?,?,?)',('test','fact','archived source','synthetic claim'))
   db.execute('INSERT INTO claim_confidence VALUES(?,?,?)',('test','unverified','graph-v1'))
   db.executemany('INSERT INTO metadata VALUES(?,?)',[('checkpoint','graph-v1'),('revision','1'),('lineage','[]')])
  with self.assertRaises(PermissionError):retrieve(graph,'test',checkpoint=f.guard)
  with closing(sqlite3.connect(graph)) as db:f.guard.source_pins[str(graph.resolve())]=snapshot(db,('metadata','nodes','claim_confidence','edges','edge_types'))
  self.assertEqual(retrieve(graph,'test',checkpoint=f.guard)['results'][0]['factual_verification_required'],True)
  with closing(sqlite3.connect(graph)) as db,db:db.execute("UPDATE metadata SET value='changed' WHERE key='checkpoint'")
  with self.assertRaises(PermissionError):retrieve(graph,'test',checkpoint=f.guard)
 def test_signed_receipt_cannot_substitute_another_reserved_operation(self):
  f=self.f;payload=dict(receipt=f.a,mac=sign(f.a,f.key));other=dict(f.a,event='other')
  with self.assertRaises(PermissionError):
   f.g.dispatch(op='a',target=f.target,worker='w',account='p',epoch=1,route='learning.transition',payload=payload,expected_digest=digest(payload),
    provider=lambda _:transition(f.p,other,sign(other,f.key),f.key,other,checkpoint=f.guard.bind('a',payload)))
  self.assertEqual(f.authority.read('synthetic-ledger')['state']['generation'],0);self.assertEqual(f.get(),'held')
 def test_transition_cannot_use_revision_route_reservation(self):
  f=self.f;f.g.registry=RouteRegistry({'learning.revision':'learning'})
  payload=dict(receipt=f.a,mac=sign(f.a,f.key))
  with self.assertRaises(PermissionError):
   f.g.dispatch(op='a',target=f.target,worker='w',account='p',epoch=1,route='learning.revision',payload=payload,expected_digest=digest(payload),
    provider=lambda _:transition(f.p,f.a,payload['mac'],f.key,f.a,checkpoint=f.guard.bind('a',payload,'learning.revision')))
  self.assertEqual(f.authority.read('synthetic-ledger')['state']['generation'],0)
 def test_old_approval_held_when_new_uncheckpointed_operation_is_uncertain(self):
  f=self.f;f.put()
  with self.assertRaises(RuntimeError):f.put(dict(f.a,event='s',action='suspend'),fault=True)
  self.assertEqual(f.get(),'held')
  with self.assertRaises(PermissionError):f.guard.recover()
 def test_advisory_waits_for_gateway_completion_after_checkpoint_finalization(self):
  f=self.f;payload=dict(receipt=f.a,mac=sign(f.a,f.key));f.payloads['a']=payload
  f.g.dispatch(op='a',target=f.target,worker='w',account='p',epoch=1,route='learning.transition',payload=payload,expected_digest=digest(payload),
   provider=lambda _:transition(f.p,f.a,payload['mac'],f.key,f.a,checkpoint=f.guard.bind('a',payload)))
  self.assertEqual(f.get(),'held');settle(f,'a',payload);self.assertEqual(f.get(),'advisory_candidate')
 def test_source_proposals_cannot_skip_checkpoint(self):
  from nexus_sandbox.incremental_learning.nexus_revision import append
  f=self.f
  with self.assertRaises(PermissionError):append(f.p.parent/'graph.db',f.p,'test','proposal',['evidence'])
 def test_existing_learning_revision_flow_uses_source_and_ledger_checkpoints(self):
  from nexus_sandbox.incremental_learning.nexus_learning_loop import run
  f=self.f;graph=f.p.parent/'proposal-graph.db'
  with closing(sqlite3.connect(graph)) as db,db:
   db.executescript('CREATE TABLE nodes(key TEXT,fact_id TEXT,evidence TEXT,claim TEXT);CREATE TABLE claim_confidence(key TEXT,factual_confidence TEXT,checkpoint_sha256 TEXT);CREATE TABLE metadata(key TEXT,value TEXT);CREATE TABLE edges(a TEXT,b TEXT,status TEXT);CREATE TABLE edge_types(a TEXT,b TEXT,kind TEXT,review_state TEXT,revision INTEGER);')
   db.execute('INSERT INTO nodes VALUES(?,?,?,?)',('test','fact','archived source','synthetic claim'))
   db.execute('INSERT INTO claim_confidence VALUES(?,?,?)',('test','unverified','graph-v1'))
   db.executemany('INSERT INTO metadata VALUES(?,?)',[('checkpoint','graph-v1'),('revision','1'),('lineage','[]')])
   pin=snapshot(db,('metadata','nodes','claim_confidence','edges','edge_types'))
  f.guard.source_pins[str(graph.resolve())]=pin
  f.g.registry=RouteRegistry({'learning.transition':'learning','learning.revision':'learning'})
  from nexus_sandbox.incremental_learning.nexus_synthesis import synthesis
  from nexus_sandbox.incremental_learning.nexus_bound_revision import bind
  revision_payload=dict(subject='test',analysis='new provisional proposal',source=synthesis(graph,'test',checkpoint=f.guard),
   evidence_references=bind(graph,['test'],checkpoint=f.guard),status='provisional',parent=f.r)
  payload=dict(revision_payload=revision_payload)
  bound=f.guard.bind('proposal',payload,'learning.revision')
  def observe(op,target):
   with closing(sqlite3.connect(f.p)) as db:
    rows=db.execute('SELECT digest,payload FROM revisions WHERE parent=?',(f.r,)).fetchall();head=snapshot(db)
   ok=len(rows)==1 and json.loads(rows[0][1])==revision_payload
   return dict(operation=op,target=target,digest=digest(payload),terminal=ok,attributed=ok,provider_ref='fixture:proposal',ledger_id='synthetic-ledger',ledger_head=head)
  f.guard.reader=reader(observe,'learning_checkpoint_readback')
  result=f.g.dispatch(op='proposal',target=f.target,worker='w',account='p',epoch=1,route='learning.revision',payload=payload,
   expected_digest=digest(payload),provider=lambda _:run(graph,f.p,'test',revision_payload['analysis'],['test'],f.r,checkpoint=bound))
  self.assertEqual(result['status'],'provisional');self.assertEqual(f.guard.validate(unsettled=True)['state']['generation'],1)
  self.assertEqual(select(f.p,result['revision_digest'],'test',f.key,checkpoint=f.guard),'held')
 def test_fresh_process_recovers_committed_pending_checkpoint(self):
  f=self.f
  def fault(stage):
   if stage=='after_commit':raise RuntimeError('interruption')
  with self.assertRaises(RuntimeError):guarded_put(f,f.a,sign(f.a,f.key),crash=fault)
  code="""import sys,json
from pathlib import Path
from types import SimpleNamespace
from il_fixtures import setup_guard,settle
from nexus_sandbox.incremental_learning.receipt_lifecycle import sign
from nexus_sandbox.incremental_learning.verified_consumer import select
p=Path(sys.argv[1]);a=json.loads(sys.argv[3]);f=SimpleNamespace(p=p,key=b'disposable-test-key')
setup_guard(f);f.payloads={'a':dict(receipt=a,mac=sign(a,f.key))};f.guard.recover();settle(f,'a',f.payloads['a'])
print(json.dumps(dict(state=select(p,sys.argv[2],'test',f.key,checkpoint=f.guard),generation=f.authority.read('synthetic-ledger')['state']['generation'])))
"""
  r=subprocess.run([sys.executable,'-c',code,str(f.p),f.r,json.dumps(f.a)],env=dict(os.environ,PYTHONPATH=os.pathsep.join(sys.path)),capture_output=True,text=True)
  self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(json.loads(r.stdout),dict(state='advisory_candidate',generation=1))

class GatewayPin(unittest.TestCase):
 def test_exact_upstream_gateway_blob_unchanged(self):
  import hashlib
  import nexus_sandbox.mutation_gateway.gateway as upstream
  raw=Path(upstream.__file__).read_bytes()
  self.assertEqual(hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest(),'4a08229549ad266b80db2136b5cf4ab096f2bbbe')
  self.assertEqual(hashlib.sha256(raw).hexdigest(),'de73bbfabfc4e86159993bdbf4c4afac7b9c186918f7c31222095ba1c49ca564')
