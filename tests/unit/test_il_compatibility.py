"""Offline controls; separate-file fixture is NOT production authority."""
import copy,json,hashlib,sqlite3,unittest
from contextlib import closing
from reader_fixture import reader
import test_il_acceptance as original
import test_claim_reconciliation as reconciliation
from il_fixtures import setup_guard
from nexus_sandbox.incremental_learning.checkpoint import CheckpointHeld,snapshot
from nexus_sandbox.incremental_learning.receipt_lifecycle import sign
from nexus_sandbox.incremental_learning.gateway_adapter import LearningAdapter
from nexus_sandbox.incremental_learning.nexus_synthesis import prepare_reconciliation_handoff
from nexus_sandbox.mutation_gateway.secure_host import SecureHost,Resource
from nexus_sandbox.mutation_gateway.gateway import Gateway,RouteRegistry

class CompatibilityTests(unittest.TestCase):
 def setUp(self):
  self.f=original.Acceptance();self.f.setUp();self.addCleanup(self.f.doCleanups)
 def test_final_effect_readback_custody_change_denied(self):
  f=self.f;f.put();old=f.guard.reader
  def observe(*a):
   e=old(*a);f.g.assign(f.target,'other','other-account',2);return e
  f.guard.reader=reader(observe,'learning_checkpoint_readback')
  with self.assertRaises(PermissionError):f.guard.observe(f.guard.bind('a',f.payloads['a']),f.guard.head())
 def test_revoked_reviewer_hmac_still_valid_but_consumer_held(self):
  f=self.f;f.put();self.assertEqual(f.get(),'advisory_candidate');f.review_allowed=False
  self.assertEqual(f.get(),'held')
 def test_missing_reviewer_authority_fails_closed(self):
  f=self.f;f.guard.reviewer_authority=None
  with self.assertRaises(PermissionError):f.put()
  self.assertEqual(f.get(),'held')
 def test_rebound_reviewer_grant_denied(self):
  f=self.f;f.guard.reviewer_authority=reader(lambda q:dict(binding=q,allowed=True,effective_reviewer='another-reviewer',grant_ref=q['grant']),'learning_reviewer_authority')
  with self.assertRaises(PermissionError):f.put()
 def test_revocation_at_pending_authority_commit_rolls_back_and_holds(self):
  f=self.f;cas=f.authority.cas
  def advance(*a):cas(*a);f.review_allowed=False
  f.guard.authority.advance=advance
  with self.assertRaises(PermissionError):f.put()
  with closing(sqlite3.connect(f.p)) as db:
   self.assertIsNone(db.execute("SELECT 1 FROM sqlite_master WHERE name='verified_lifecycle'").fetchone())
  self.assertIsNotNone(f.authority.read('synthetic-ledger')['state']['pending'])
  with self.assertRaises(PermissionError):f.guard.recover()
 def test_revocation_after_commit_no_redispatch_then_read_only_recovery(self):
  from il_fixtures import guarded_put,settle
  f=self.f
  def interrupted(stage):
   if stage=='after_commit':f.review_allowed=False
  with self.assertRaises(PermissionError):guarded_put(f,f.a,sign(f.a,f.key),crash=interrupted)
  self.assertEqual(f.get(),'held')
  with self.assertRaises(PermissionError):f.guard.recover()
  f.review_allowed=True;f.guard.recover();settle(f,'a',f.payloads['a'])
  self.assertEqual(f.get(),'advisory_candidate')
  with closing(sqlite3.connect(f.p)) as db:self.assertEqual(db.execute('SELECT count(*) FROM verified_lifecycle').fetchone(),(1,))
 def test_reviewer_revoked_during_final_checkpoint_read_holds(self):
  f=self.f;f.put();calls=[]
  def read(id):
   calls.append(id)
   if len(calls)==3:f.review_allowed=False
   return f.authority.read(id)
  f.guard.authority.reader=reader(read,'learning_checkpoint_authority')
  self.assertEqual(f.get(),'held')
 def packet(self,denied=(),conflict=False):
  f=self.f;x=reconciliation.ReconciliationTests();x.setUp()
  if conflict:x.claims[1]['polarity']='deny'
  def authority(q):return dict(binding=q,allowed=q['source_id'] not in denied,grant_ref='synthetic-source-grant')
  def lineage(q):return dict(binding=q,**x.families[q['source_id']])
  return prepare_reconciliation_handoff(x.claims,verified_sources=x.sources,
   authority_reader=reader(authority,'reconciliation_authority'),lineage_reader=reader(lineage,'reconciliation_lineage'),
   principal=lambda:('w','p'),checkpoint=f.guard)
 def test_conflict_handoff_preserves_both_citations_and_history(self):
  p=self.packet(conflict=True);r=p['reconciliation']
  self.assertEqual(r['relations'][0]['relation'],'POTENTIAL_CONFLICT');self.assertEqual(len(r['relations'][0]['citations']),2)
  self.assertFalse(p['learning_approval']);self.assertEqual(p['provider_writes'],0)
  with closing(sqlite3.connect(self.f.p)) as db:self.assertEqual(db.execute('SELECT count(*) FROM revisions').fetchone(),(1,))
 def test_restricted_evidence_propagation_has_no_hidden_metadata(self):
  p=self.packet(denied={'s2'});s=json.dumps(p)
  self.assertNotIn('s2',s);self.assertNotIn('family2',s);self.assertEqual(p['reconciliation']['relations'],[])
 def test_handoff_replay_uses_one_existing_lifecycle_effect(self):
  f=self.f;p=self.packet();self.assertEqual(p,self.packet());raw=json.dumps(p,sort_keys=True);revision=hashlib.sha256(raw.encode()).hexdigest()
  # Disposable initial ledger: install the provisional packet before creating
  # a NEW fixture checkpoint authority. Never reset a retained operational one.
  path=f.p.parent/'handoff-ledger.db'
  with closing(sqlite3.connect(path)) as db,db:
   db.execute('CREATE TABLE revisions(digest TEXT PRIMARY KEY,subject TEXT,parent TEXT,payload TEXT)')
   db.execute('INSERT INTO revisions VALUES(?,?,?,?)',(revision,'test',None,raw))
  from types import SimpleNamespace
  h=SimpleNamespace(p=path,key=f.key);res=Resource('forge','synthetic-handoff','ledger')
  gateway=Gateway(f.p.parent/'handoff-gateway.db',RouteRegistry({'learning.transition':'forge'}))
  setup_guard(h,gateway=gateway,target=res.key(),authority_name='handoff-authority.db')
  receipt=dict(f.a,event='handoff',revision=revision,evidence=p['sha256']);payload=dict(receipt=receipt,mac=sign(receipt,h.key));h.payloads['handoff']=payload
  self.assertEqual(res.key(),h.target)
  host=SecureHost(gateway=h.g,principal=lambda:('w','p'),resolve=lambda alias:res,send=lambda resource,route,payload:adapter.provider(resource,route,payload))
  host.authorize('handoff',res,'w','p',1,'learning.transition',payload)
  adapter=LearningAdapter(secure_host=host,guard=h.guard,key=h.key,jobs={'handoff':dict(alias='ledger',receipt=receipt,mac=payload['mac'])})
  a=adapter.execute('handoff');self.assertEqual(adapter.execute('handoff'),a)
  with closing(sqlite3.connect(path)) as db:
   self.assertEqual(db.execute('SELECT count(*) FROM verified_lifecycle').fetchone(),(1,));self.assertEqual(db.execute('SELECT payload FROM revisions').fetchone(),(raw,))
  self.assertEqual(h.authority.read('synthetic-ledger')['state']['generation'],1)
  changed=dict(receipt,evidence='changed');other=LearningAdapter(secure_host=host,guard=h.guard,key=h.key,jobs={'handoff':dict(alias='ledger',receipt=changed,mac=sign(changed,h.key))})
  with self.assertRaises(PermissionError):other.execute('handoff')
 def test_authority_unavailable_handoff_holds(self):
  self.f.authority.fail_read=True
  with self.assertRaises(PermissionError):self.packet()

 def test_operational_adapter_final_readback_already_fails_closed(self):
  import test_il_checkpoints as checkpoints
  f=self.f;a=checkpoints.operational(f);a.execute('a');old=f.guard.reader
  def observe(*args):
   e=old(*args);f.g.assign(f.target,'other','other-account',2);return e
  f.guard.reader=reader(observe,'learning_checkpoint_readback')
  with self.assertRaises(PermissionError):a.execute('a')
  with closing(sqlite3.connect(f.p)) as db:self.assertEqual(db.execute('SELECT count(*) FROM verified_lifecycle').fetchone(),(1,))
 def test_handoff_caller_cannot_replace_learning_identity(self):
  with self.assertRaises(PermissionError):prepare_reconciliation_handoff([],verified_sources={},authority_reader=None,lineage_reader=None,principal=lambda:('other','caller'),checkpoint=self.f.guard)
 def test_handoff_requires_existing_guard(self):
  with self.assertRaises(PermissionError):prepare_reconciliation_handoff([],verified_sources={},authority_reader=None,lineage_reader=None,principal=lambda:('w','p'),checkpoint=None)

 def test_checkpointed_correction_preserves_old_exact_revision(self):
  import test_il_checkpoints as checkpoints
  x=checkpoints.Checkpoints();x.setUp()
  try:
   x.test_existing_learning_revision_flow_uses_source_and_ledger_checkpoints()
   f=x.f
   with closing(sqlite3.connect(f.p)) as db:
    rows=db.execute('SELECT digest,parent,payload FROM revisions').fetchall()
   self.assertEqual(len(rows),2)
   old=next(r for r in rows if r[0]==f.r);child=next(r for r in rows if r[1]==f.r)
   self.assertIsNone(old[1]);self.assertEqual(hashlib.sha256(old[2].encode()).hexdigest(),f.r)
   self.assertEqual(json.loads(child[2])['status'],'provisional')
  finally:x.doCleanups()
