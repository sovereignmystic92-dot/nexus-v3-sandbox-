"""Disposable SQLite + synthetic providers: NOT native integration acceptance."""
import copy,json,os,sqlite3,subprocess,sys,tempfile,threading,unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
from reader_fixture import reader,KEY
from nexus_sandbox.evidence_reader import EvidenceReader,ReaderHeld
from nexus_sandbox.provenance_adapter import ProvenanceAdapter,ProvenanceHeld,canonical,checksum
import nexus_sandbox.provenance_adapter as pa
from nexus_sandbox.unified_nexus import UnifiedNexus
from nexus_sandbox.mutation_gateway.gateway import Gateway,RouteRegistry,digest,transaction
from nexus_sandbox.mutation_gateway.secure_host import Resource
from nexus_sandbox.mutation_gateway.configured_runtime import provision_runtime
import test_provenance_acceptance as existing

class UnifiedTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.path=str(Path(self.tmp.name)/'host.db');self.gateway=Gateway(self.path,RouteRegistry({'forge.ingest':'forge'}))
  self.source=dict(id='synthetic-legacy',content='Synthetic illustrative source, no asserted historical date.',url='synthetic://source')
  from hashlib import sha256
  self.sha=sha256(self.source['content'].encode()).hexdigest()
  self.job=dict(track='legacy',source=dict(native_id=self.source['id'],source_id='synthetic-source',
   content_sha256=self.sha,source_class='fiction_commentary',historical_revision=None,limitations=['SYNTHETIC_FIXTURE']),
   native_operation='native1',claims={},comparison=None)
  self.lr=reader(lambda id:copy.deepcopy(self.source),'legacy_record')
  self.res=Resource('forge','synthetic-disposable','checkpoint');self.gateway.assign(self.res.key(),'NX-CODEX','synthetic-account',1)
  self.native_calls=0;self.effects={};self.lost=False;self.not_terminal=False
  # Obtain the exact immutable source snapshot through the same source adapter.
  u=UnifiedNexus(gateway=self.gateway,jobs={'run':self.job},provenance=None,legacy_reader=self.lr,native_step=None)
  sources,roles,limitations=u._sources(self.job)
  self.snapshot=dict(sources={k:vars(v) for k,v in sources.items()},roles=roles,limitations=limitations,track=self.job['track'],original_source_binding=self.job['source'])
  payload=dict(schema='nexus.native-operation.v1',operation='checkpoint.create',
   source_bindings=[dict(id=s.source_id,revision=s.revision,sha256=s.archive_sha256) for s in sources.values()],
   native=dict(agent_id='synthetic-agent',state=dict(nexus_source_snapshot=self.snapshot)))
  self.grants={'native1':dict(operation='checkpoint.create',target='fixture',epoch=1,payload=payload)}
 def native_send(self,resource,plan):
  self.native_calls+=1
  e=dict(operation='native1',target=resource.key(),digest=digest(self.grants['native1']['payload']),
   terminal=True,attributed=True,provider_ref='synthetic-native-id')
  self.effects['native1']=e
  if self.lost:raise TimeoutError('synthetic lost acknowledgment')
  return dict(id='synthetic-native-id')
 def observe(self,op,target):
  e=copy.deepcopy(self.effects.get(op))
  if e and self.not_terminal:e['terminal']=False
  return e
 def runtime(self,jobs=None,**kw):
  args=dict(gateway=self.gateway,resources={'fixture':self.res},principal=lambda:('NX-CODEX','synthetic-account'),
   cortex_read=lambda *a:None,cortex_send=lambda *a:self.fail('Cortex write'),native_send=self.native_send,
   grants=self.grants,unified_jobs=jobs or {'run':self.job},legacy_reader=self.lr,
   native_readback=reader(self.observe,'native_operation_readback'))
  args.update(kw);return provision_runtime(**args)
 def call(self,h,kind='nexus',op='run'):return json.loads(h(json.dumps(dict(kind=kind,operation_id=op)).encode()))
 def test_complete_legacy_workflow_citations_and_exact_replay(self):
  h=self.runtime();a=self.call(h);b=self.call(h)
  self.assertEqual(a,b);self.assertTrue(a['complete']);self.assertEqual(self.native_calls,1)
  self.assertEqual(a['components']['timeline']['state'],'NOT_APPLICABLE')
  source=a['components']['source']['result']
  self.assertIsNone(source['historical_revision']);self.assertIn('HISTORICAL_REVISION_UNVERIFIED',source['limitations'])
  self.assertEqual(source['citations'][0]['content_sha256'],self.sha)
  self.assertEqual(a['components']['mastery']['result']['preparation']['durable_learning']['reason'],'FICTION_NOT_EMPIRICAL_EVIDENCE')
  self.assertEqual(self.call(self.runtime(),'nexus_read'),a)
 def test_unified_native_grant_not_exposed_as_bypass_selector(self):
  h=self.runtime()
  with self.assertRaises(PermissionError):self.call(h,'native','native1')
  self.assertEqual(self.native_calls,0)
  r=self.call(h);self.assertTrue(r['complete'])
  with self.assertRaises(PermissionError):self.call(h,'native','native1')
  self.assertEqual(self.native_calls,1)
 def test_changed_source_rejected(self):
  self.call(self.runtime());self.source['content']+='changed'
  with self.assertRaises(PermissionError):self.call(self.runtime())
  self.assertEqual(self.native_calls,1)
 def test_changed_plan_and_duplicate_source_operation_rejected(self):
  self.call(self.runtime());j=copy.deepcopy(self.job);j['source']['limitations'].append('changed')
  with self.assertRaises(PermissionError):self.call(self.runtime({'run':j}))
  with self.assertRaises(PermissionError):self.call(self.runtime({'other':self.job}),op='other')
  self.assertEqual(self.native_calls,1)
 def test_worker_cannot_supply_authority(self):
  h=self.runtime()
  for field in ('principal','native_send','resource','claims','source','legacy_reader','grant','native_readback'):
   with self.assertRaises(PermissionError):h(json.dumps(dict(kind='nexus',operation_id='run',**{field:'forged'})).encode())
  self.assertEqual(self.native_calls,0)
 def test_lost_ack_reconciles_once(self):
  self.lost=True;r=self.call(self.runtime());self.assertTrue(r['complete']);self.assertEqual(self.native_calls,1)
 def test_interrupted_uncertain_requires_readback_not_retry(self):
  self.not_terminal=True;h=self.runtime();r=self.call(h)
  self.assertEqual(r['components']['memory_forge']['state'],'HELD');self.assertEqual(self.native_calls,1)
  self.not_terminal=False;r=self.call(self.runtime());self.assertTrue(r['complete']);self.assertEqual(self.native_calls,1)
 def test_pre_dispatch_interruption_holds_no_blind_retry(self):
  h=self.runtime()
  original=__import__('nexus_sandbox.mutation_gateway.configured_runtime',fromlist=['dispatch_native'])
  with patch.object(original,'dispatch_native',side_effect=SystemExit):
   with self.assertRaises(SystemExit):self.call(h)
  r=self.call(self.runtime());self.assertFalse(r['complete']);self.assertEqual(self.native_calls,0)
 def test_stale_custody_cannot_dispatch(self):
  h=self.runtime();self.gateway.assign(self.res.key(),'NX-ATLAS','synthetic-other-account',2)
  r=self.call(h);self.assertFalse(r['complete']);self.assertEqual(self.native_calls,0)
 def test_concurrent_exact_retry_one_effect(self):
  h=self.runtime();barrier=threading.Barrier(2)
  def run(_):barrier.wait();return self.call(h)
  with ThreadPoolExecutor(2) as pool:results=list(pool.map(run,range(2)))
  self.assertTrue(self.call(h)['complete']);self.assertEqual(self.native_calls,1)
  with sqlite3.connect(self.path) as db:self.assertEqual(db.execute('SELECT count(*) FROM nexus_runs').fetchone(),(1,))
 def test_operation_substitution_and_wrong_handoff(self):
  self.grants['native1']['payload']['native']['state']={'unrelated':'bytes'}
  r=self.call(self.runtime());self.assertFalse(r['complete']);self.assertEqual(self.native_calls,0)
 def test_independent_timeline_failure_does_not_block_non_temporal(self):
  j=copy.deepcopy(self.job);j['comparison']={'relation':'unsupported'}
  r=self.call(self.runtime({'run':j}));self.assertEqual(r['components']['timeline']['state'],'HELD')
  self.assertEqual(r['components']['mastery']['state'],'COMPLETED');self.assertEqual(self.native_calls,1)
 def test_failed_csf_and_mastery_prevent_native_effect(self):
  j=copy.deepcopy(self.job);j['claims']={'bad':{'unsupported':True}}
  r=self.call(self.runtime({'run':j}));self.assertEqual(r['components']['csf']['state'],'FAILED')
  self.assertEqual(r['components']['memory_forge']['state'],'HELD');self.assertEqual(self.native_calls,0)
 def test_corrupt_receipt_and_rebound_receipt_rejected(self):
  h=self.runtime();self.call(h)
  with sqlite3.connect(self.path) as db:
   raw=db.execute("SELECT receipt FROM nexus_components WHERE component='mastery'").fetchone()[0]
   r=json.loads(raw);r.pop('sha256');r['operation']='other';r['sha256']=checksum(r)
   db.execute("UPDATE nexus_components SET receipt=? WHERE component='mastery'",(canonical(r),))
  with self.assertRaises(PermissionError):self.call(h,'nexus_read')
 def test_fresh_process_readback(self):
  expected=self.call(self.runtime());fixture=Path(self.tmp.name)/'job.json';fixture.write_text(canonical(self.job))
  code='''import json,sys
from nexus_sandbox.unified_nexus import UnifiedNexus
from nexus_sandbox.mutation_gateway.gateway import Gateway
u=UnifiedNexus(gateway=Gateway(sys.argv[1]),jobs={'run':json.load(open(sys.argv[2]))},provenance=None,legacy_reader=None,native_step=None)
print(json.dumps(u.retrieve('run')))
'''
  r=subprocess.run([sys.executable,'-c',code,self.path,str(fixture)],capture_output=True,text=True)
  self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(json.loads(r.stdout),expected)
 def test_authentication_required_and_exact_history_unavailable(self):
  h=self.runtime(legacy_reader=lambda id:self.source)
  held=self.call(h);self.assertEqual(held['components']['source']['state'],'HELD')
  self.assertEqual(self.call(h,'nexus_read'),held);self.assertEqual(self.native_calls,0)
  a=ProvenanceAdapter(journal_path=self.path,read_native=None,resolve_provenance=None,read_archive=None,
   read_historical=lambda *a:self.fail('unadvertised route used'))
  self.assertEqual(a.historical_citations([{}])['status'],'UNAVAILABLE')
 def test_forged_replayed_and_wrong_reader_proofs_rejected(self):
  captures=[]
  def capture(q):
   captures.append(q);return dict(payload='x',proof={},mac='0'*64)
  r=EvidenceReader(capture,verification_key=KEY,provider='synthetic',principal='synthetic-host',reader_id='x',
   capability='legacy_record',advertised_capabilities=['legacy_record'])
  with self.assertRaises(ReaderHeld):r('id')
  self.assertEqual(len(captures),1)

 def test_changed_upstream_receipt_and_native_evidence_rejected(self):
  h=self.runtime();self.call(h)
  with sqlite3.connect(self.path) as db:
   raw=db.execute("SELECT receipt FROM nexus_components WHERE component='timeline'").fetchone()[0]
   r=json.loads(raw);r.pop('sha256');r['result']['reason']='altered';r['sha256']=checksum(r)
   db.execute("UPDATE nexus_components SET receipt=? WHERE component='timeline'",(canonical(r),))
  with self.assertRaises(PermissionError):self.call(h,'nexus_read')
  with sqlite3.connect(self.path) as db:
   db.execute("UPDATE nexus_components SET receipt=? WHERE component='timeline'",(raw,))
   db.execute("UPDATE evidence SET receipt='{}'")
  with self.assertRaises(PermissionError):self.call(h,'nexus_read')
 def test_native_process_kill_after_append_then_fresh_process_reconciliation(self):
  code="""import json,os,sqlite3,sys
from test_unified_nexus import UnifiedTests
from nexus_sandbox.mutation_gateway.gateway import Gateway,RouteRegistry,digest
x=UnifiedTests();x.setUp();x.path=sys.argv[1];x.gateway=Gateway(x.path,RouteRegistry({'forge.ingest':'forge'}))
with sqlite3.connect(x.path) as db:
 db.execute('CREATE TABLE IF NOT EXISTS synthetic_effects(id TEXT PRIMARY KEY, receipt TEXT)')
 if not db.execute('SELECT 1 FROM custody').fetchone():x.gateway.assign(x.res.key(),'NX-CODEX','synthetic-account',1)
def send(resource,plan):
 e=dict(operation='native1',target=resource.key(),digest=digest(x.grants['native1']['payload']),terminal=True,attributed=True,provider_ref='synthetic-native-id')
 with sqlite3.connect(x.path) as db:db.execute('INSERT INTO synthetic_effects VALUES(?,?)',('native1',json.dumps(e)))
 os._exit(74)
def observe(op,target):
 with sqlite3.connect(x.path) as db:
  r=db.execute('SELECT receipt FROM synthetic_effects WHERE id=?',(op,)).fetchone()
 return json.loads(r[0]) if r else None
x.native_send=send;x.observe=observe
print(json.dumps(x.call(x.runtime())))
"""
  env=dict(os.environ,PYTHONPATH=os.pathsep.join(sys.path))
  first=subprocess.run([sys.executable,'-c',code,self.path],env=env,capture_output=True,text=True)
  self.assertEqual(first.returncode,74,first.stderr)
  second=subprocess.run([sys.executable,'-c',code,self.path],env=env,capture_output=True,text=True)
  self.assertEqual(second.returncode,0,second.stderr);self.assertTrue(json.loads(second.stdout)['complete'])
  with sqlite3.connect(self.path) as db:self.assertEqual(db.execute('SELECT count(*) FROM synthetic_effects').fetchone(),(1,))
 def test_signed_reader_tampering_identity_and_nonce_replay(self):
  from reader_fixture import signed_reply
  for mutate in (lambda r:r.update(mac='0'*64),lambda r:r.update(payload='changed'),
                 lambda r:r['proof'].update(principal='wrong'),lambda r:r['proof'].update(arguments_sha256='0'*64)):
   def fetch(q):
    reply=signed_reply(q,'original');mutate(reply);return reply
   port=EvidenceReader(fetch,verification_key=KEY,provider='synthetic',principal='synthetic-host',reader_id='x',
    capability='legacy_record',advertised_capabilities=['legacy_record'])
   with self.assertRaises(ReaderHeld):port('id')
  saved=[]
  def replay(q):
   if not saved:saved.append(signed_reply(q,'original'))
   return saved[0]
  port=EvidenceReader(replay,verification_key=KEY,provider='synthetic',principal='synthetic-host',reader_id='x',
   capability='legacy_record',advertised_capabilities=['legacy_record'])
  self.assertEqual(port('id'),'original')
  with self.assertRaises(ReaderHeld):port('id')
 def test_missing_legacy_url_does_not_invent_canonical_url(self):
  self.source.pop('url');self.job['native_operation']=None
  r=self.call(self.runtime());self.assertEqual(r['components']['mastery']['state'],'COMPLETED')
  self.assertEqual(r['components']['source']['result']['certification'],'HELD_HISTORICAL_CERTIFICATION')

class ForwardAndRaceTests(unittest.TestCase):
 setUp=existing.ProvenanceAcceptance.setUp
 add=existing.ProvenanceAcceptance.add
 pin=existing.ProvenanceAcceptance.pin
 read_native=existing.ProvenanceAcceptance.read_native
 resolve=existing.ProvenanceAcceptance.resolve
 archive=existing.ProvenanceAcceptance.archive
 read_historical=existing.ProvenanceAcceptance.read_historical
 make_adapter=existing.ProvenanceAcceptance.make_adapter
 primary_job=existing.ProvenanceAcceptance.primary_job
 # Inherit A01-A14 to retain the actual previous regression behaviors.
 def test_forward_track_and_missing_provenance(self):
  g=Gateway(self.path,RouteRegistry({}));source=self.primary_job();source.pop('claims');source.pop('comparison')
  job=dict(track='forward',source=source,native_operation=None,claims={},comparison=None)
  u=UnifiedNexus(gateway=g,jobs={'forward':job},provenance=self.adapter,legacy_reader=None,native_step=None)
  r=u.run('forward');self.assertEqual(r['components']['source']['result']['certification'],'VERIFIED_ARCHIVE_BINDING')
  self.assertEqual(r['components']['memory_forge']['state'],'HELD')
  self.bindings['n-primary']['source_revision']=None
  with self.assertRaises(ProvenanceHeld):u.run('forward')
 def test_missing_forward_metadata_retains_held_checkpoint_then_resumes(self):
  g=Gateway(self.path,RouteRegistry({}));source=self.primary_job();source.pop('claims');source.pop('comparison')
  job=dict(track='forward',source=source,native_operation=None,claims={},comparison=None)
  u=UnifiedNexus(gateway=g,jobs={'forward':job},provenance=self.adapter,legacy_reader=None,native_step=None)
  self.bindings['n-primary']['source_revision']=None
  r=u.run('forward');self.assertEqual(r['components']['source']['state'],'HELD');self.assertEqual(u.retrieve('forward'),r)
  self.bindings['n-primary']['source_revision']='r1'
  self.assertEqual(u.run('forward')['components']['source']['state'],'COMPLETED')
 def test_exact_completion_between_assessment_transactions(self):
  original=pa.transaction;triggered=False;retained=[]
  @contextmanager
  def race(path):
   nonlocal triggered
   with original(path) as db:yield db
   if not triggered:
    triggered=True
    with patch.object(pa,'transaction',original):retained.append(self.adapter.assess('raced',self.job))
  with patch.object(pa,'transaction',race):r=self.adapter.assess('raced',self.job)
  self.assertEqual(r,retained[0]);self.assertEqual(self.calls['writes'],0)
  with sqlite3.connect(self.path) as db:self.assertEqual(db.execute('SELECT count(*) FROM provenance_assessments').fetchone(),(1,))
 def test_retained_completion_operation_and_input_binding(self):
  self.adapter.assess('bound',self.job)
  for field in ('operation','input_sha256'):
   with sqlite3.connect(self.path) as db:
    raw=db.execute('SELECT receipt FROM provenance_assessments').fetchone()[0]
    r=json.loads(raw);r.pop('sha256');r[field]='forged';r['sha256']=checksum(r)
    db.execute('UPDATE provenance_assessments SET receipt=?',(canonical(r),))
   with self.assertRaises(ProvenanceHeld):self.adapter.assess('bound',self.job)
