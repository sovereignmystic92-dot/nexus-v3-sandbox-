"""Disposable C02/C03/C04 advisory controls; not native or formal acceptance."""
import copy,hashlib,json,os,subprocess,sys,unittest
from reader_fixture import reader
from nexus_sandbox.knowledge_mastery_claims import prepare_reconciliation
from nexus_sandbox.provenance_adapter import VerifiedSource,ProvenanceHeld

class ReconciliationTests(unittest.TestCase):
 def setUp(self):
  self.sources={};self.claims=[];self.denied=set();self.families={};self.lineage_calls=[]
  self.add('a','s1','First measured passage.','family1');self.add('b','s2','Second measured passage.','family2')
 def add(self,cid,sid,text,family):
  h=hashlib.sha256(text.encode()).hexdigest()
  self.sources[sid]=VerifiedSource('native:'+sid,h,sid,'r1',h,text,'https://example.invalid/'+sid,'documentary_source','synthetic-source-witness','pinned')
  self.claims.append(dict(claim_id=cid,source_id=sid,source_revision='r1',source_sha256=h,start_byte=0,end_byte=len(text.encode()),passage_sha256=h,normalized_proposition='scoped measurement rises',polarity='affirm',scope='same population',time='same interval',epistemic_class='empirical',review_state='pending_independent_review',authority_scope='synthetic-read'))
  self.families[sid]=dict(state='verified',family_id=family,independent_of=['family2' if family=='family1' else 'family1'],evidence_ref='synthetic-family-witness:'+sid)
 def run_case(self,claims=None):
  def authority(q):return dict(binding=q,allowed=q['source_id'] not in self.denied,grant_ref='synthetic-existing-read-grant')
  def lineage(q):self.lineage_calls.append(q['source_id']);return dict(binding=q,**self.families[q['source_id']])
  return prepare_reconciliation(self.claims if claims is None else claims,verified_sources=self.sources,
      authority_reader=reader(authority,'reconciliation_authority'),lineage_reader=reader(lineage,'reconciliation_lineage'),principal=lambda:('NX-CODEX','synthetic-caller'))
 def kinds(self):return [r['relation'] for r in self.run_case()['relations']]
 def test_c02_same_origin_distinct_anchors_one_family(self):
  text='First passage. Second passage.';h=hashlib.sha256(text.encode()).hexdigest()
  s=self.sources['s1'];self.sources['s1']=VerifiedSource(s.native_id,h,s.source_id,s.revision,h,text,s.url,s.source_class,s.evidence_ref,s.revision_resolution)
  for c,start,end in zip(self.claims,[0,15],[14,30]):
   c.update(source_id='s1',source_sha256=h,start_byte=start,end_byte=end,passage_sha256=hashlib.sha256(text.encode()[start:end]).hexdigest())
  r=self.run_case();self.assertEqual([x['relation'] for x in r['relations']],['SAME_FAMILY'])
  self.assertNotEqual(r['claims'][0]['start_byte'],r['claims'][1]['start_byte']);self.assertFalse(r['relations'][0]['independent_support'])
  self.assertEqual(self.run_case(),r)
 def test_c03_verified_independent_support_no_confidence_change(self):
  r=self.run_case();self.assertEqual(self.kinds(),['INDEPENDENT_SUPPORT']);self.assertEqual(r['confidence_changes'],0);self.assertEqual(len(r['relations'][0]['citations']),2)
 def test_secondary_citing_study_not_independent(self):
  self.families['s2'].update(family_id='family1',independent_of=[])
  self.assertEqual(self.kinds(),['SAME_FAMILY'])
 def test_unknown_lineage_abstains_even_for_opposing_words(self):
  self.families['s2']={'state':'unknown'};self.claims[1]['polarity']='deny'
  self.assertEqual(self.kinds(),['UNRESOLVED'])
 def test_one_sided_independence_not_enough(self):
  self.families['s2']['independent_of']=[];self.assertEqual(self.kinds(),['UNRESOLVED'])
 def test_c04_conflict_retains_both_assertions(self):
  self.claims[1]['polarity']='deny';before=copy.deepcopy(self.claims);r=self.run_case()
  self.assertEqual(self.kinds(),['POTENTIAL_CONFLICT']);self.assertEqual(self.claims,before);self.assertEqual(len(r['relations'][0]['citations']),2)
 def test_same_family_opposition_does_not_hide_conflict(self):
  self.families['s2'].update(family_id='family1',independent_of=[]);self.claims[1]['polarity']='deny'
  self.assertEqual(self.kinds(),['SAME_FAMILY','POTENTIAL_CONFLICT'])
 def test_other_scope_or_time_not_direct_conflict(self):
  self.claims[1]['polarity']='deny'
  for field in ('scope','time'):
   old=self.claims[1][field];self.claims[1][field]='different';self.assertEqual(self.kinds(),['UNRESOLVED']);self.claims[1][field]=old
 def test_restricted_evidence_has_no_output_or_lineage_leak(self):
  self.denied={'s2'};r=self.run_case();calls=list(self.lineage_calls);self.assertEqual(r,self.run_case([self.claims[0]]))
  self.assertEqual(calls,['s1']);self.assertNotIn('s2',json.dumps(r));self.assertEqual(r['relations'],[])
 def test_changed_source_bytes_rejected(self):
  s=self.sources['s1'];self.sources['s1']=VerifiedSource(s.native_id,s.native_sha256,s.source_id,s.revision,s.archive_sha256,s.text+'changed',s.url,s.source_class,s.evidence_ref,s.revision_resolution)
  with self.assertRaises(ProvenanceHeld):self.run_case()
 def test_changed_revision_or_passage_rejected(self):
  self.claims[0]['source_revision']='wrong'
  with self.assertRaises(ProvenanceHeld):self.run_case()
  self.claims[0]['source_revision']='r1';self.claims[0]['passage_sha256']='0'*64
  with self.assertRaises(ProvenanceHeld):self.run_case()
 def test_unknown_historical_revision_preserved_not_backfilled(self):
  s=self.sources['s1'];self.sources['s1']=VerifiedSource(s.native_id,s.native_sha256,s.source_id,None,s.archive_sha256,s.text,s.url,s.source_class,s.evidence_ref,s.revision_resolution)
  self.claims[0]['source_revision']=None;r=self.run_case();self.assertIsNone(r['claims'][0]['source_revision']);self.assertEqual(self.kinds(),['UNRESOLVED'])
 def test_fiction_cannot_corroborate_empirical_claim(self):
  self.claims[1]['epistemic_class']='fiction';self.assertEqual(self.kinds(),['UNRESOLVED'])
 def test_input_order_replay_and_fresh_process_match(self):
  r=self.run_case();self.assertEqual(r,self.run_case(list(reversed(self.claims))))
  code='from test_claim_reconciliation import ReconciliationTests;import json;x=ReconciliationTests();x.setUp();print(json.dumps(x.run_case(),sort_keys=True))'
  p=subprocess.run([sys.executable,'-c',code],env=dict(os.environ,PYTHONPATH=os.pathsep.join(sys.path)),capture_output=True,text=True)
  self.assertEqual(p.returncode,0,p.stderr);self.assertEqual(json.loads(p.stdout),r)
 def test_missing_authenticated_ports_hold(self):
  with self.assertRaises(PermissionError):prepare_reconciliation(self.claims,verified_sources=self.sources,authority_reader=lambda *a:True,lineage_reader=None,principal=lambda:('NX-CODEX','synthetic-caller'))

 def test_restricted_family_not_leaked_through_other_witness(self):
  self.add('c','s3','Third measured passage.','family3');self.denied={'s2'}
  r=self.run_case();self.assertNotIn('family2',json.dumps(r));self.assertNotIn('s2',json.dumps(r))
