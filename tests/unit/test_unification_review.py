"""Athena 7612844334 reproductions; synthetic providers, never native acceptance."""
import copy,json,sqlite3,unittest
from unittest.mock import patch
import test_unified_nexus as existing
from reader_fixture import reader
from nexus_sandbox.unified_nexus import UnifiedNexus
from nexus_sandbox.provenance_adapter import ProvenanceAdapter,checksum
from nexus_sandbox.mutation_gateway.configured_runtime import provision_runtime
from nexus_sandbox.mutation_gateway.gateway import digest

class ReviewTests(existing.UnifiedTests):
 # This loader suppresses inherited cases below; original suite runs separately.
 def variant(self,job,op,*,lr=None,provenance=None):
  lr=lr or self.lr
  u=UnifiedNexus(gateway=self.gateway,jobs={op:job},provenance=provenance,legacy_reader=lr,native_step=None)
  sources,roles,limitations=u._sources(job)
  snapshot=dict(sources={k:vars(v) for k,v in sources.items()},roles=roles,limitations=limitations,
                track=job['track'],original_source_binding=job['source'])
  payload=dict(schema='nexus.native-operation.v1',operation='checkpoint.create',
   source_bindings=[dict(id=s.source_id,revision=s.revision,sha256=s.archive_sha256) for s in sources.values()],
   native=dict(agent_id='synthetic-agent',state=dict(nexus_source_snapshot=snapshot)))
  native_op=job['native_operation']
  grants={native_op:dict(operation='checkpoint.create',target='fixture',epoch=1,payload=payload)}
  def send(resource,plan):
   self.native_calls+=1
   self.effects[native_op]=dict(operation=native_op,target=resource.key(),digest=digest(payload),
    terminal=True,attributed=True,provider_ref='synthetic:'+native_op)
   return dict(id='synthetic:'+native_op)
  return provision_runtime(gateway=self.gateway,resources={'fixture':self.res},principal=lambda:('NX-CODEX','synthetic-account'),
   cortex_read=lambda *a:None,cortex_send=lambda *a:self.fail('Cortex write'),native_send=send,grants=grants,
   unified_jobs={op:job},legacy_reader=lr,provenance_adapter=provenance,
   native_readback=reader(lambda op,target:copy.deepcopy(self.effects.get(op)),'native_operation_readback'))
 def forward(self,revision='r1'):
  body=self.source['content'];source_id=self.job['source']['source_id'];native_id=self.source['id']
  adapter=ProvenanceAdapter(journal_path=self.path,
   read_native=reader(lambda id:dict(id=id,content=body),'native_record'),
   resolve_provenance=reader(lambda id,h:dict(native_id=id,native_sha256=h,source_id=source_id,
    source_revision=revision,archive_sha256=self.sha,evidence_ref='synthetic:binding'),'provenance_binding'),
   read_archive=reader(lambda id,rev:dict(source_id=id,revision=rev,raw=body.encode(),
    url='https://app.notion.com/p/synthetic'),'archive_revision'))
  job=dict(track='forward',source=dict(roles=[dict(role='primary',native_id=native_id)],
   expected_sources=[dict(source_id=source_id,revision=revision,archive_sha256=self.sha,source_class='fiction_commentary')]),
   native_operation='native2',claims={},comparison=None)
  return job,adapter
 def test_review_reader_rotation_no_second_effect(self):
  self.assertTrue(self.call(self.variant(self.job,'run'))['complete'])
  job=copy.deepcopy(self.job);job['native_operation']='native2'
  h=self.variant(job,'other',lr=reader(lambda id:copy.deepcopy(self.source),'legacy_record',reader_id='rotated-reader'))
  with self.assertRaises(PermissionError):self.call(h,op='other')
  self.assertEqual(self.native_calls,1)
 def test_review_metadata_change_no_second_effect(self):
  self.assertTrue(self.call(self.variant(self.job,'run'))['complete'])
  self.source['url']='https://app.notion.com/p/synthetic';self.source['updated_at']='synthetic-new-metadata'
  job=copy.deepcopy(self.job);job['native_operation']='native2';job['source']['limitations'].append('extra observation')
  with self.assertRaises(PermissionError):self.call(self.variant(job,'other'),op='other')
  self.assertEqual(self.native_calls,1)
 def test_review_legacy_then_forward_same_capture_no_second_effect(self):
  self.assertTrue(self.call(self.variant(self.job,'run'))['complete'])
  job,a=self.forward()
  with self.assertRaises(PermissionError):self.call(self.variant(job,'other',provenance=a),op='other')
  self.assertEqual(self.native_calls,1)
 def test_review_transient_preparation_failure_restored_dependency(self):
  h=self.runtime()
  with patch('nexus_sandbox.unified_nexus.prepare_source',side_effect=RuntimeError('synthetic transient')):
   first=self.call(h)
  self.assertEqual(first['components']['csf']['state'],'FAILED');self.assertEqual(self.native_calls,0)
  second=self.call(self.runtime())
  self.assertEqual(second['components']['csf']['state'],'COMPLETED')
  self.assertTrue(second['complete']);self.assertEqual(self.native_calls,1)
  self.assertEqual(second['durable_learning'],'HELD_EXISTING_REVIEW_AND_PUBLICATION_GATES')
  self.assertEqual(len(second['preparation_recovery_evidence']),1)
  with sqlite3.connect(self.path) as db:
   history=json.loads(db.execute('SELECT evidence FROM nexus_preparation_history').fetchone()[0])
  self.assertEqual(history['receipts']['csf'],first['components']['csf'])
  self.assertEqual(self.call(self.runtime()),second)
 def test_review_forward_then_legacy_no_second_effect(self):
  job,a=self.forward();self.assertTrue(self.call(self.variant(job,'forward',provenance=a),op='forward')['complete'])
  with self.assertRaises(PermissionError):self.call(self.variant(self.job,'legacy'),op='legacy')
  self.assertEqual(self.native_calls,1)
 def test_review_distinct_verified_revisions_preserved(self):
  job,a=self.forward('r1');self.assertTrue(self.call(self.variant(job,'first',provenance=a),op='first')['complete'])
  job,a=self.forward('r2');job['native_operation']='native3'
  self.assertTrue(self.call(self.variant(job,'second',provenance=a),op='second')['complete'])
  self.assertEqual(self.native_calls,2)
 def test_review_legacy_unverified_revision_cannot_evade_dedup(self):
  self.call(self.variant(self.job,'run'));job=copy.deepcopy(self.job)
  job['native_operation']='native2';job['source']['historical_revision']='unverified-r2'
  with self.assertRaises(PermissionError):self.call(self.variant(job,'other'),op='other')
  self.assertEqual(self.native_calls,1)
 def test_review_uncertain_native_effect_fences_preparation_retry(self):
  self.job['comparison']={'relation':'chronology_only'}
  self.not_terminal=True;h=self.runtime()
  with patch('nexus_sandbox.unified_nexus.compare_source_roles',side_effect=RuntimeError('synthetic timeline failure')):
   first=self.call(h)
  self.assertEqual(first['components']['timeline']['state'],'FAILED');self.assertEqual(self.native_calls,1)
  self.not_terminal=False
  second=self.call(self.runtime());self.assertEqual(second['components']['timeline'],first['components']['timeline'])
  self.assertEqual(second['components']['memory_forge']['state'],'COMPLETED')
  self.assertEqual(self.native_calls,1);self.assertEqual(second['preparation_recovery_evidence'],[])
  self.assertIn('RETAIN_HOLD_FOR_REMEDIATION',second['preparation_retry_policy'])
 def test_review_changed_inputs_cannot_resume_or_erase_failure(self):
  with patch('nexus_sandbox.unified_nexus.prepare_source',side_effect=RuntimeError('transient')):self.call(self.runtime())
  job=copy.deepcopy(self.job);job['source']['limitations'].append('changed')
  with self.assertRaises(PermissionError):self.call(self.runtime({'run':job}))
  with sqlite3.connect(self.path) as db:self.assertEqual(db.execute('SELECT count(*) FROM nexus_preparation_history').fetchone(),(0,))
  self.assertEqual(self.native_calls,0)
 def test_review_corrupt_recovery_history_rejected(self):
  with patch('nexus_sandbox.unified_nexus.prepare_source',side_effect=RuntimeError('transient')):self.call(self.runtime())
  self.call(self.runtime())
  with sqlite3.connect(self.path) as db:db.execute("UPDATE nexus_preparation_history SET evidence='{}'")
  with self.assertRaises(PermissionError):self.call(self.runtime(),'nexus_read')
  self.assertEqual(self.native_calls,1)
 def test_review_concurrent_preparation_recovery_one_effect(self):
  from concurrent.futures import ThreadPoolExecutor
  with patch('nexus_sandbox.unified_nexus.prepare_source',side_effect=RuntimeError('transient')):self.call(self.runtime())
  h=self.runtime()
  with ThreadPoolExecutor(2) as pool:list(pool.map(lambda _:self.call(h),range(2)))
  self.assertTrue(self.call(h)['complete']);self.assertEqual(self.native_calls,1)


def load_tests(loader,tests,pattern):
 return unittest.TestSuite(ReviewTests(name) for name in loader.getTestCaseNames(ReviewTests) if name.startswith('test_review_'))
