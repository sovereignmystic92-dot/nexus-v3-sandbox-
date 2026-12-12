"""Synthetic host ports only. Never count as actual provider authorization."""
import copy,json,sqlite3,tempfile,unittest,subprocess,sys,os
from pathlib import Path
from hashlib import sha256
from reader_fixture import reader
import test_unified_nexus as fixture
from nexus_sandbox.provenance_adapter import ProvenanceAdapter,ExactVersionBinding,ProvenanceHeld,checksum,canonical
from nexus_sandbox.knowledge_mastery_exchange import RestoredMasteryReader
from nexus_sandbox.mutation_gateway.native_bindings import NativeProviderBinding,GRAY,GLEANN
from nexus_sandbox.mutation_gateway.configured_runtime import provision_runtime

class HostTests(unittest.TestCase):
 def setUp(self):
  self.f=fixture.UnifiedTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
  self.allowed=True;self.methods=['checkpoint_save'];self.wrong=False
 def provider(self):
  f=self.f
  def catalog(service,engine,profile):return dict(service=service,engine_sha256=engine,profile=profile,transport='mcp',methods=self.methods)
  def authority(binding):return dict(binding=binding,allowed=self.allowed,grant_ref='synthetic-effective-grant',effective_principal=binding['principal'])
  def invoke(service,plan,context):
   lost=f.lost;f.lost=False;f.native_send(f.res,plan);f.lost=lost
   with sqlite3.connect(f.path) as db:a=json.loads(db.execute('SELECT authorization FROM native_provider_intents').fetchone()[0])
   a.pop('sha256');f.effects['native1']['authorization']=a
   if lost:raise TimeoutError('synthetic lost acknowledgment')
   return dict(id='synthetic-native-id')
  def observe(op,target):
   e=f.observe(op,target)
   if e and self.wrong:e['digest']='0'*64
   return e
  return NativeProviderBinding(journal_path=f.path,service='synthetic-forge',catalog=reader(catalog,'native_catalog'),
   authority=reader(authority,'native_authority'),readback=reader(observe,'native_operation_readback'),invoke=invoke)
 def test_bound_native_dispatch_and_restart_replay_once(self):
  f=self.f;r=f.call(f.runtime(native_provider=self.provider()));self.assertTrue(r['complete'])
  self.assertEqual(f.call(f.runtime(native_provider=self.provider())),r);self.assertEqual(f.native_calls,1)
 def test_denied_effective_grant_no_effect_no_retry(self):
  f=self.f;self.allowed=False;h=f.runtime(native_provider=self.provider());self.assertFalse(f.call(h)['complete']);self.assertEqual(f.native_calls,0)
  self.allowed=True;self.assertFalse(f.call(h)['complete']);self.assertEqual(f.native_calls,0)
 def test_substring_catalog_is_not_an_advertisement(self):
  self.methods='checkpoint_save_disabled'
  self.assertFalse(self.f.call(self.f.runtime(native_provider=self.provider()))['complete'])
  self.assertEqual(self.f.native_calls,0)
 def test_mutated_authorization_challenge_denied(self):
  provider=self.provider()
  def altered(binding):
   binding['source_bindings'][0]['revision']='other'
   return dict(binding=binding,allowed=True,grant_ref='synthetic',effective_principal=binding['principal'])
  provider.authority=reader(altered,'native_authority')
  self.assertFalse(self.f.call(self.f.runtime(native_provider=provider))['complete'])
  self.assertEqual(self.f.native_calls,0)
 def test_recovery_rejects_writer_as_readback_principal(self):
  provider=self.provider()
  self.assertTrue(self.f.call(self.f.runtime(native_provider=provider))['complete'])
  with sqlite3.connect(self.f.path) as db:
   provider.reader.principal=json.loads(db.execute('SELECT context FROM native_provider_intents').fetchone()[0])['principal']
  with self.assertRaises(PermissionError):provider.observe('native1',self.f.res.key())
  self.assertEqual(self.f.native_calls,1)
 def test_unadvertised_method_no_effect(self):
  f=self.f;self.methods=[];self.assertFalse(f.call(f.runtime(native_provider=self.provider()))['complete']);self.assertEqual(f.native_calls,0)
 def test_lost_ack_retains_provider_intent_and_reconciles(self):
  f=self.f;f.lost=True;self.assertTrue(f.call(f.runtime(native_provider=self.provider()))['complete']);self.assertEqual(f.native_calls,1)
 def test_wrong_independent_readback_held_then_recovers_without_send(self):
  f=self.f;self.wrong=True;h=f.runtime(native_provider=self.provider());self.assertFalse(f.call(h)['complete'])
  self.wrong=False;self.assertTrue(f.call(h)['complete']);self.assertEqual(f.native_calls,1)
 def test_stale_custody_and_competing_worker_denied(self):
  f=self.f;h=f.runtime(native_provider=self.provider());f.gateway.assign(f.res.key(),'NX-ATLAS','other',2)
  self.assertFalse(f.call(h)['complete']);self.assertEqual(f.native_calls,0)
 def test_revoked_grant_blocks_retained_completion_read(self):
  f=self.f;h=f.runtime(native_provider=self.provider());self.assertTrue(f.call(h)['complete'])
  self.allowed=False
  with self.assertRaises(PermissionError):f.call(h,'nexus_read')
  self.assertEqual(f.native_calls,1)
 def test_native_host_process_interruption_recovers_one_persistent_effect(self):
  code="""import sys,json,sqlite3,os
from test_native_restore_bindings import HostTests
from nexus_sandbox.mutation_gateway.gateway import Gateway,RouteRegistry,digest
x=HostTests();x.setUp();f=x.f;f.path=sys.argv[1];f.gateway=Gateway(f.path,RouteRegistry({'forge.ingest':'forge'}))
with sqlite3.connect(f.path) as db:
 db.execute('CREATE TABLE IF NOT EXISTS synthetic_native_effects(id TEXT PRIMARY KEY, receipt TEXT)')
 if not db.execute('SELECT 1 FROM custody').fetchone():f.gateway.assign(f.res.key(),'NX-CODEX','synthetic-account',1)
def send(resource,plan):
 with sqlite3.connect(f.path) as db:
  a=json.loads(db.execute('SELECT authorization FROM native_provider_intents').fetchone()[0]);a.pop('sha256')
  e=dict(operation='native1',target=resource.key(),digest=digest(f.grants['native1']['payload']),terminal=True,attributed=True,provider_ref='synthetic-native-id',authorization=a)
  db.execute('INSERT INTO synthetic_native_effects VALUES(?,?)',('native1',json.dumps(e)))
 os._exit(79)
def observe(op,target):
 with sqlite3.connect(f.path) as db:r=db.execute('SELECT receipt FROM synthetic_native_effects WHERE id=?',(op,)).fetchone()
 return json.loads(r[0]) if r else None
f.native_send=send;f.observe=observe
print(json.dumps(f.call(f.runtime(native_provider=x.provider()))))
"""
  with tempfile.TemporaryDirectory() as t:
   path=str(Path(t)/'host.db');env=dict(os.environ,PYTHONPATH=os.pathsep.join(sys.path))
   first=subprocess.run([sys.executable,'-c',code,path],env=env,capture_output=True,text=True)
   self.assertEqual(first.returncode,79,first.stderr)
   second=subprocess.run([sys.executable,'-c',code,path],env=env,capture_output=True,text=True)
   self.assertEqual(second.returncode,0,second.stderr);self.assertTrue(json.loads(second.stdout)['complete'])
   with sqlite3.connect(path) as db:self.assertEqual(db.execute('SELECT count(*) FROM synthetic_native_effects').fetchone(),(1,))
 def test_corrupt_provider_intent_cannot_reconcile(self):
  f=self.f;f.not_terminal=True;p=self.provider();h=f.runtime(native_provider=p);self.assertFalse(f.call(h)['complete'])
  with sqlite3.connect(f.path) as db:db.execute("UPDATE native_provider_intents SET authorization='{}'")
  with self.assertRaises(PermissionError):p.observe('native1',f.res.key())
  self.assertEqual(f.native_calls,1)

class HistoricalTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.path=str(Path(self.t.name)/'host.db')
  self.raw='Synthetic retired original citation.';self.h=sha256(self.raw.encode()).hexdigest();self.rev='r1';self.allowed=True
  self.native=dict(id='retired-id',content=self.raw,citation_ref='native:old',state='retired',replaced_by='current-id',native_version_hash='native-token-v1')
  def catalog(*a):return dict(service='synthetic-forge',engine_sha256=GRAY,exact_id_methods=['memory_search:id'])
  def lineage(id,version):return dict(native_id=id,native_version_hash=version,content_sha256=self.h,
   citation_ref='native:old',state='retired',replaced_by='current-id',source_id='source1',source_sha256='a'*64,
   source_revision=self.rev,revision_evidence_ref='independent-creation-witness' if self.rev else None,provenance_ref='retained-version-receipt')
  self.binding=ExactVersionBinding(service='synthetic-forge',engine_sha256=GRAY,catalog=reader(catalog,'native_catalog'),
   read_exact_id=reader(lambda *a:copy.deepcopy(self.native),'native_exact_id'),read_lineage=reader(lineage,'retained_lineage'),
   authority=reader(lambda b:dict(binding=b,allowed=self.allowed,grant_ref='synthetic-read-grant'),'historical_authority'),principal=lambda:('NX-CODEX','synthetic-account'))
  self.spec=dict(native_id='retired-id',native_version_hash='native-token-v1',content_sha256=self.h)
 def test_agreeing_invalid_successors_held(self):
  original=self.binding.lineage
  for state,successor in [('retired',None),('retired','retired-id'),('current','other')]:
   self.native.update(state=state,replaced_by=successor)
   self.binding.lineage=reader(lambda *a:dict(original(*a),state=state,replaced_by=successor),'retained_lineage')
   with self.assertRaises(ProvenanceHeld):self.binding.lookup(self.spec)
 def test_unwitnessed_revision_is_unknown(self):
  original=self.binding.lineage
  self.binding.lineage=reader(lambda *a:dict(original(*a),revision_evidence_ref=None),'retained_lineage')
  result=self.binding.lookup(self.spec)
  self.assertEqual(result['status'],'ABSTAIN_HISTORICAL_REVISION_UNKNOWN')
  self.assertIsNone(result['record']['source_revision'])
 def test_exact_retired_body_revision_and_citation(self):
  r=self.binding.lookup(self.spec);self.assertEqual(r['status'],'VERIFIED_EXACT_VERSION');self.assertEqual(r['record']['source_revision'],'r1')
  self.assertEqual(self.binding.lookup(self.spec),r)
 def test_wrong_version_and_content_rejected(self):
  self.native['native_version_hash']='current-token'
  with self.assertRaises(PermissionError):self.binding.lookup(self.spec)
  self.native['native_version_hash']='native-token-v1';self.native['content']+='changed'
  with self.assertRaises(PermissionError):self.binding.lookup(self.spec)
 def test_haiti_style_unknown_revision_abstains_without_backfill(self):
  self.rev=None;r=self.binding.lookup(self.spec);self.assertEqual(r['status'],'ABSTAIN_HISTORICAL_REVISION_UNKNOWN');self.assertIsNone(r['record']['source_revision'])
 def test_exact_historical_read_consistent_in_fresh_process(self):
  code="from test_native_restore_bindings import HistoricalTests;import json;x=HistoricalTests();x.setUp();print(json.dumps(x.binding.lookup(x.spec)))"
  result=subprocess.run([sys.executable,'-c',code],env=dict(os.environ,PYTHONPATH=os.pathsep.join(sys.path)),capture_output=True,text=True)
  self.assertEqual(result.returncode,0,result.stderr);self.assertEqual(json.loads(result.stdout),self.binding.lookup(self.spec))
 def test_current_record_exact_version_and_citation(self):
  self.native.update(id='current-id',content='Synthetic current version.',citation_ref='native:current',state='current',replaced_by=None,native_version_hash='native-token-v2')
  spec=dict(native_id='current-id',native_version_hash='native-token-v2',content_sha256=sha256(self.native['content'].encode()).hexdigest())
  self.binding.lineage=reader(lambda id,version:dict(native_id=id,native_version_hash=version,content_sha256=spec['content_sha256'],
   citation_ref='native:current',state='current',replaced_by=None,source_id='source2',source_sha256='b'*64,source_revision='r2',
   revision_evidence_ref='independent-current-creation-witness',provenance_ref='retained-current-receipt'),'retained_lineage')
  result=self.binding.lookup(spec);self.assertEqual(result['status'],'VERIFIED_EXACT_VERSION');self.assertEqual(result['record']['source_revision'],'r2')
 def test_wrong_citation_not_substituted(self):
  self.native['citation_ref']='wrong-citation'
  with self.assertRaises(PermissionError):self.binding.lookup(self.spec)
 def test_authority_denial(self):
  self.allowed=False
  with self.assertRaises(PermissionError):self.binding.lookup(self.spec)
 def test_no_implicit_fallback_when_not_provisioned(self):
  a=ProvenanceAdapter(journal_path=self.path,read_native=None,resolve_provenance=None,read_archive=None)
  self.assertEqual(a.historical_citations([self.spec])['status'],'UNAVAILABLE')

class RestoredTests(unittest.TestCase):
 def setUp(self):
  self.records=[dict(id='r1',name='one',content='Source-attributed synthetic evidence only.',version=2,archived=False,dependencies=['two','two'],owner='original-owner',default_assignee=None,parent='two',inherit_permissions=True,created_at='original-created',updated_at='original-updated'),
   dict(id='r2',name='two',content='Synthetic dependency evidence.',version=1,archived=True,dependencies=[],owner='original-owner',default_assignee=None,parent=None,inherit_permissions=True,created_at='original-created',updated_at='original-updated')]
  self.payload=canonical(self.records).encode();self.manifest=dict(schema='nexus.restored-corpus.v1',payloads=[dict(key='original',sha256=sha256(self.payload).hexdigest(),scope='frozen_v89')],root=dict(id='r1',version=2),record_count=2,dependency_count=2,parent_count=1)
  self.allowed=True;self.changed=False;self.wrong_version=False;self.received=[]
 def make(self,**overrides):
  def query(binding):
   self.received.append(binding)
   return dict(binding=binding,hits=[dict(source_id='r1',version=2,native_id='native:r1',rank=1,vector_rank=1,start_byte=0,end_byte=len(self.records[0]['content'].encode()))])
  def record(namespace,id,version):
   r=copy.deepcopy(next(x for x in self.records if x['id']==id))
   if self.changed:r['archived']=not r['archived']
   if self.wrong_version:r['version']+=1
   return dict(namespace=namespace,engine_sha256=GLEANN,native_id='native:'+id,record=r)
  args=dict(manifest=self.manifest,expected_manifest_sha256=checksum(self.manifest),payloads={'original':self.payload},namespace='synthetic-restored',engine_sha256=GLEANN,
   query_reader=reader(query,'restored_query'),record_reader=reader(record,'restored_record'),
   authority_reader=reader(lambda b:dict(binding=b,allowed=self.allowed,grant_ref='synthetic-read-grant'),'restored_authority'),
   principal=lambda:('NX-CODEX','synthetic-account'),evidence_grade='synthetic',model_identity='synthetic-test-model')
  args.update(overrides);return RestoredMasteryReader(**args)
 def test_cortex_free_query_exact_citations_dependencies_replay(self):
  job=dict(query='Unchanged synthetic question?',limit=5);a=self.make().query(job);b=self.make().query(job)
  self.assertEqual(a,b);self.assertEqual(a['status'],'EVIDENCE_PREPARED');self.assertEqual(a['provider_writes'],0);self.assertEqual(a['cortex_calls'],0)
  self.assertEqual([x['id'] for x in a['citations'][0]['dependencies']],['r2','r2'])
  self.assertEqual(a['citations'][0]['record_version'],2);self.assertIsNone(a['citations'][0]['historical_source_revision'])
  self.assertEqual(self.received[0]['query'],job['query']);self.assertNotIn('expected_ids',self.received[0])
 def test_restored_query_consistent_in_fresh_process(self):
  code="from test_native_restore_bindings import RestoredTests;import json;x=RestoredTests();x.setUp();print(json.dumps(x.make().query(dict(query='q',limit=5))))"
  result=subprocess.run([sys.executable,'-c',code],env=dict(os.environ,PYTHONPATH=os.pathsep.join(sys.path)),capture_output=True,text=True)
  self.assertEqual(result.returncode,0,result.stderr);self.assertEqual(json.loads(result.stdout),self.make().query(dict(query='q',limit=5)))
 def test_changed_payload_manifest_and_duplicate_records_rejected(self):
  with self.assertRaises(PermissionError):self.make(payloads={'original':self.payload+b' '})
  with self.assertRaises(PermissionError):self.make(expected_manifest_sha256='0'*64)
 def test_duplicate_and_dangling_source_envelopes_rejected(self):
  records=self.records+[copy.deepcopy(self.records[0])];payload=canonical(records).encode()
  manifest=copy.deepcopy(self.manifest);manifest['payloads'][0]['sha256']=sha256(payload).hexdigest();manifest['record_count']=3
  with self.assertRaises(PermissionError):self.make(manifest=manifest,expected_manifest_sha256=checksum(manifest),payloads={'original':payload})
  records=copy.deepcopy(self.records);records[0]['dependencies']=['missing'];payload=canonical(records).encode()
  manifest['payloads'][0]['sha256']=sha256(payload).hexdigest();manifest['record_count']=2;manifest['dependency_count']=1
  with self.assertRaises(PermissionError):self.make(manifest=manifest,expected_manifest_sha256=checksum(manifest),payloads={'original':payload})
 def test_wrong_native_version_or_field_rejected(self):
  self.changed=True
  with self.assertRaises(PermissionError):self.make().query(dict(query='q',limit=5))
  self.changed=False;self.wrong_version=True
  with self.assertRaises(PermissionError):self.make().query(dict(query='q',limit=5))
 def test_missing_worker_blocks_query(self):
  with self.assertRaises(ProvenanceHeld):self.make(principal=lambda:(' ','account')).query(dict(query='test',limit=1))
  self.assertEqual(self.received,[])
 def test_numeric_substitutions_are_held(self):
  for field,value in [('rank',True),('version',2.0)]:
   original=self.make().query_reader
   def query(binding):
    result=original(binding)
    result['hits'][0][field]=value
    return result
   with self.assertRaises(ProvenanceHeld):
    self.make(query_reader=reader(query,'restored_query')).query(dict(query='test',limit=1))
 def test_missing_model_pin_holds_before_query(self):
  r=self.make(model_identity=None).query(dict(query='q',limit=5));self.assertEqual(r['status'],'HELD');self.assertEqual(self.received,[])
 def test_read_grant_failure(self):
  self.allowed=False
  with self.assertRaises(PermissionError):self.make().query(dict(query='q',limit=5))
  self.assertEqual(self.received,[])
 def test_missing_native_ports_reports_held_not_success(self):
  r=self.make(query_reader=None,record_reader=None,authority_reader=None).query(dict(query='q',limit=5))
  self.assertEqual(r['status'],'HELD')
 def test_configured_query_wire_cortex_disabled_no_caller_bindings(self):
  from nexus_sandbox.mutation_gateway.gateway import Gateway
  with tempfile.TemporaryDirectory() as t:
   handle=provision_runtime(gateway=Gateway(str(Path(t)/'host.db')),resources={},principal=lambda:('NX-CODEX','synthetic-account'),
    cortex_read=None,cortex_send=None,native_send=None,grants={},restored_reader=self.make(),restored_jobs={'R1':dict(query='q',limit=5)})
   r=json.loads(handle(b'{"kind":"mastery_query","operation_id":"R1"}'));self.assertEqual(r['status'],'EVIDENCE_PREPARED')
   with self.assertRaises(PermissionError):handle(b'{"kind":"mastery_query","operation_id":"R1","query":"forged"}')
