"""Synthetic mailbox protocol tests, not cross-environment custody proof."""
import copy,json,sqlite3,tempfile,unittest,subprocess,sys,os
from pathlib import Path
from nexus_sandbox.assignment_bridge import AssignmentBridge,discover,envelope,claim_path
from nexus_sandbox.mutation_gateway.gateway import Gateway,RouteRegistry,digest,transaction

ID='NX-SYNTHETIC-ASSIGNMENT-01'
TEXT='### '+ID+' — test\n\nLiteral source; no commands executed.\n\n### NX-OTHER-01 — other\nbody\n'

class BridgeTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.path=str(Path(self.tmp.name)/'host.db')
  self.identity=('NX-CODEX','synthetic-account')
  self.authority={ID:dict(id=ID,sha256=discover(TEXT)[ID],scope='offline-engineering',reference='synthetic-owner-direction')}
  self.g=Gateway(self.path,RouteRegistry({'orchestrator.create':'assignment'}))
  self.b=self.make();self.b.validate(TEXT,ID,page_revision='observed-page-edit')
 def make(self):return AssignmentBridge(gateway=self.g,principal=lambda:self.identity,authority=self.authority)
 def claimed(self):
  c=self.b.begin_claim(ID,invocation='synthetic-invocation');self.c=c;self.commit='a'*40
  self.e=dict(operation='claim:'+ID,target='assignment:'+ID,digest=digest(c),terminal=True,attributed=True,provider_ref=self.commit)
  return self.b.claim_observed(ID,claim=c,commit=self.commit,readback=lambda *a:copy.deepcopy(self.e))
 def event(self,**kw):
  args=dict(event_id='progress1',expected_state='CLAIMED',state='IN_PROGRESS',body={'message':'synthetic progress'},current_section_sha256=self.authority[ID]['sha256'],current_claim=self.b.retrieve(ID)['claim'])
  args.update(kw);return self.b.event(ID,**args)
 def test_exact_section_and_page_append(self):
  self.assertEqual(self.b.validate(TEXT+'unrelated append',ID,page_revision='later')['observed_page_revision'],'observed-page-edit')
  self.assertEqual(len(discover(TEXT)),2)
 def test_duplicate_heading_denied(self):
  with self.assertRaises(PermissionError):discover(TEXT+'\n### '+ID+' — duplicate\n')
 def test_unapproved_assignment_denied(self):
  with self.assertRaises(PermissionError):self.b.validate(TEXT,'NX-OTHER-01',page_revision='r')
 def test_changed_revision_denied(self):
  with self.assertRaises(PermissionError):self.b.validate(TEXT.replace('Literal','Changed'),ID,page_revision='r')
 def test_source_instruction_does_not_grant_authority(self):
  with self.assertRaises(PermissionError):envelope(TEXT,ID,page_revision='r',approval=None)
 def test_duplicate_claim_and_conflicting_worker_denied(self):
  self.claimed()
  with self.assertRaises(PermissionError):self.b.begin_claim(ID,invocation='again')
  self.identity=('NX-ATLAS','other')
  with self.assertRaises(PermissionError):self.b.validate(TEXT,ID,page_revision='r')
 def test_intent_before_external_claim_and_lost_ack_no_retry(self):
  c=self.b.begin_claim(ID,invocation='one');self.assertEqual(self.g.state('claim:'+ID),('UNCERTAIN',))
  with self.assertRaises(PermissionError):self.b.begin_claim(ID,invocation='two')
  with self.assertRaises(PermissionError):self.g.assign('assignment:'+ID,'NX-ATLAS','other',2)
  e=dict(operation='claim:'+ID,target='assignment:'+ID,digest=digest(c),terminal=True,attributed=True,provider_ref='b'*40)
  b=self.make();self.assertEqual(b.claim_observed(ID,claim=c,commit='b'*40,readback=lambda *a:e)['state'],'CLAIMED')
 def test_wrong_readback_remains_uncertain(self):
  c=self.b.begin_claim(ID,invocation='one')
  with self.assertRaises(PermissionError):self.b.claim_observed(ID,claim=c,commit='a'*40,readback=lambda *a:{})
  self.assertEqual(self.g.state('claim:'+ID),('UNCERTAIN',))
 def test_event_replay_once_conflict_denied(self):
  self.claimed();first=self.event();self.assertEqual(self.event(),first)
  with self.assertRaises(PermissionError):self.event(body={'message':'changed'})
  self.assertEqual(len(self.b.retrieve(ID)['events']),1)
 def test_exact_claim_cannot_be_rebound_after_verification(self):
  self.claimed();altered=dict(self.c,invocation='changed')
  with self.assertRaises(PermissionError):self.b.claim_observed(ID,claim=altered,commit=self.commit,readback=lambda *a:self.e)
 def test_stale_custody_denies_progress(self):
  self.claimed();self.g.assign('assignment:'+ID,'NX-ATLAS','other',2)
  with self.assertRaises(PermissionError):self.event()
 def test_source_or_remote_claim_changed_denied(self):
  self.claimed()
  with self.assertRaises(PermissionError):self.event(current_section_sha256='0'*64)
  with self.assertRaises(PermissionError):self.event(current_claim={})
 def test_author_cannot_verify(self):
  self.claimed()
  with self.assertRaises(PermissionError):self.event(state='VERIFIED')
 def test_interruption_state_does_not_dispatch(self):
  self.claimed();self.event()
  claim=self.b.retrieve(ID)['claim']
  self.b.event(ID,event_id='recovery',expected_state='IN_PROGRESS',state='RECOVERY_REQUIRED',body={'reason':'interrupted; reconcile effects first'},current_section_sha256=self.authority[ID]['sha256'],current_claim=claim)
  self.assertEqual(self.make().retrieve(ID)['state'],'RECOVERY_REQUIRED')
  with self.assertRaises(PermissionError):self.make().begin_claim(ID,invocation='retry')
 def test_corrupt_event_receipt_denied(self):
  self.claimed();self.event()
  with transaction(self.path) as db:db.execute("UPDATE assignment_events SET receipt='{}'")
  with self.assertRaises((PermissionError,KeyError)):self.b.retrieve(ID)
 def test_lost_projection_with_custody_denies_reconstruction(self):
  self.claimed()
  with transaction(self.path) as db:db.execute('DELETE FROM assignment_projection')
  with self.assertRaises(PermissionError):self.make().validate(TEXT,ID,page_revision='r')
 def test_fresh_process_retrieval(self):
  self.claimed();self.event()
  code='''import sys,json
from nexus_sandbox.assignment_bridge import AssignmentBridge
from nexus_sandbox.mutation_gateway.gateway import Gateway,RouteRegistry
b=AssignmentBridge(gateway=Gateway(sys.argv[1],RouteRegistry({'orchestrator.create':'assignment'})),principal=lambda:('NX-CODEX','synthetic-account'),authority=json.loads(sys.argv[2]))
print(json.dumps(b.retrieve(sys.argv[3]),sort_keys=True))'''
  r=subprocess.run([sys.executable,'-c',code,self.path,json.dumps(self.authority),ID],env=dict(os.environ,PYTHONPATH=os.pathsep.join(sys.path)),capture_output=True,text=True)
  self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(json.loads(r.stdout),self.b.retrieve(ID))
 def test_revoked_authority_denied(self):
  self.claimed();self.authority[ID]['reference']='different'
  with self.assertRaises(PermissionError):self.make().retrieve(ID)

 def test_concurrent_claim_reservation_only_one_plan(self):
  from concurrent.futures import ThreadPoolExecutor
  def attempt(i):
   try:return self.make().begin_claim(ID,invocation='synthetic-'+str(i))
   except PermissionError:return None
  with ThreadPoolExecutor(max_workers=4) as pool:results=list(pool.map(attempt,range(4)))
  self.assertEqual(sum(x is not None for x in results),1)
  with transaction(self.path) as db:self.assertEqual(db.execute('SELECT count(*) FROM ops').fetchone(),(1,))
 def test_separator_newlines_do_not_change_revision(self):
  single='### '+ID+' — one\nbody\n'
  self.assertEqual(discover(single)[ID],discover(single+'\n\n### NX-NEXT-01 — next\ntext\n')[ID])
 def test_missing_principal_denied(self):
  self.identity=('NX-CODEX','')
  with self.assertRaises(PermissionError):self.b.begin_claim(ID,invocation='one')
 def test_wrong_gateway_route_denied(self):
  g=Gateway(self.path,RouteRegistry({'orchestrator.create':'other'}))
  b=AssignmentBridge(gateway=g,principal=lambda:self.identity,authority=self.authority)
  with self.assertRaises(PermissionError):b.begin_claim(ID,invocation='one')

 def test_progress_and_question_keep_current_state(self):
  self.claimed();self.event()
  self.event(event_id='progress2',expected_state='IN_PROGRESS',state='IN_PROGRESS',body={'question':'synthetic clarification'})
  r=self.b.retrieve(ID);self.assertEqual(r['state'],'IN_PROGRESS');self.assertEqual(len(r['events']),2)
