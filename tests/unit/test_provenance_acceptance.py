import copy
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from reader_fixture import reader
from nexus_sandbox.provenance_adapter import ProvenanceAdapter,ProvenanceHeld,VerifiedSource
from nexus_sandbox.provenance_timeline import parse_adoption_date,compare_source_roles
from nexus_sandbox.mutation_gateway.configured_runtime import provision_runtime
from nexus_sandbox.mutation_gateway.gateway import Gateway,RouteRegistry


def sha(text):return hashlib.sha256(text.encode()).hexdigest()


class ProvenanceAcceptance(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=str(Path(self.tmp.name)/'assessment.db')
        self.native={};self.bindings={};self.archives={};self.historical={}
        self.calls={'native':0,'provenance':0,'archive':0,'historical':0,'writes':0}
        self.add('n-primary','s-primary','Synthetic primary analysis source.')
        self.add('n-left','s-left','α Synthetic resolution adopted 2 October 2023.')
        self.add('n-right','s-right','Synthetic resolution adopted 30 September 2025.')
        roles=[dict(role='primary',native_id='n-primary'),dict(role='comparison_left',native_id='n-left'),
               dict(role='comparison_right',native_id='n-right')]
        def span(id,literal):
            raw=self.archives[id+'|r1']['text'].encode();start=raw.index(literal.encode())
            return dict(start_byte=start,end_byte=start+len(literal.encode()))
        self.job=dict(roles=roles,expected_sources=[self.pin(n) for n in self.native],claims={},
                      comparison=dict(relation='chronology_only',left=span('s-left','2 October 2023'),
                                      right=span('s-right','30 September 2025')))
        self.adapter=self.make_adapter()

    def add(self,native_id,source_id,text):
        self.native[native_id]=dict(id=native_id,content='Derived native body '+native_id)
        self.bindings[native_id]=dict(native_id=native_id,native_sha256=sha(self.native[native_id]['content']),
            source_id=source_id,source_revision='r1',archive_sha256=sha(text),evidence_ref='retained:'+native_id)
        self.archives[source_id+'|r1']=dict(source_id=source_id,revision='r1',text=text,
                                           url='https://app.notion.com/p/synthetic')

    def pin(self,native_id):
        b=self.bindings[native_id]
        return dict(source_id=b['source_id'],revision='r1',archive_sha256=b['archive_sha256'],
                    source_class='documentary_source')

    def read_native(self,id):
        self.calls['native']+=1;return copy.deepcopy(self.native[id])

    def resolve(self,id,digest):
        self.calls['provenance']+=1;return copy.deepcopy(self.bindings[id])

    def archive(self,id,revision):
        self.calls['archive']+=1;r=copy.deepcopy(self.archives[id+'|'+revision])
        r['raw']=r.pop('text').encode();return r

    def read_historical(self,id,version):
        self.calls['historical']+=1;return copy.deepcopy(self.historical.get(id))

    def make_adapter(self,**kw):
        args=dict(journal_path=self.path,read_native=self.read_native,resolve_provenance=self.resolve,
                  read_archive=self.archive,read_historical=self.read_historical);args.update(kw)
        for key,cap in [('read_native','native_record'),('resolve_provenance','provenance_binding'),('read_archive','archive_revision'),('read_historical','historical_exact'),('recover_revision','contemporaneous_revision')]:
            if args.get(key) is not None:args[key]=reader(args[key],cap)
        return ProvenanceAdapter(**args)

    def primary_job(self,classification='documentary_source'):
        pin=self.pin('n-primary');pin['source_class']=classification
        return dict(roles=[dict(role='primary',native_id='n-primary')],expected_sources=[pin],claims={},comparison=None)

    def test_A01_valid_native_archive_binding_and_separate_roles(self):
        job,sources,roles=self.adapter.verify_inputs(self.job)
        self.assertEqual(sources['n-primary'].archive_sha256,sha(self.archives['s-primary|r1']['text']))
        self.assertEqual(roles['primary'],'n-primary')
        self.assertNotIn(roles['primary'],[roles['comparison_left'],roles['comparison_right']])
        r=self.adapter.assess('A1',self.job)
        self.assertEqual(r['assessment']['source']['id'],'s-primary')
        self.assertEqual(r['timeline']['left']['source_id'],'s-left')
        self.assertEqual(self.calls['writes'],0)

    def test_A02_wrong_native_id(self):
        self.native['n-primary']['id']='wrong-native'
        with self.assertRaises(ProvenanceHeld):self.adapter.verify_inputs(self.job)

    def test_A03_changed_native_body(self):
        self.native['n-primary']['content']+=' altered'
        with self.assertRaises(ProvenanceHeld):self.adapter.verify_inputs(self.job)

    def test_A04_changed_archive_bytes(self):
        self.archives['s-primary|r1']['text']+=' changed'
        with self.assertRaises(ProvenanceHeld):self.adapter.verify_inputs(self.job)

    def test_A05_revision_missing_wrong_and_uniquely_recovered_without_rewrite(self):
        original=copy.deepcopy(self.bindings['n-primary'])
        self.bindings['n-primary']['source_revision']='wrong'
        with self.assertRaises(ProvenanceHeld):self.adapter.verify_inputs(self.job)
        self.bindings['n-primary']['source_revision']=None
        with self.assertRaises(ProvenanceHeld):self.adapter.verify_inputs(self.job)
        witness=dict(original,kind='contemporaneous_revision_binding',evidence_ref='independent:creation-event')
        adapter=self.make_adapter(recover_revision=lambda *a:[copy.deepcopy(witness)])
        _,sources,_=adapter.verify_inputs(self.job)
        self.assertEqual(sources['n-primary'].revision,'r1')
        self.assertIsNone(self.bindings['n-primary']['source_revision'])
        adapter=self.make_adapter(recover_revision=lambda *a:[witness,dict(witness,source_revision='r2')])
        with self.assertRaises(ProvenanceHeld):adapter.verify_inputs(self.job)

    def test_A06_worker_cannot_forge_binding_ports_or_archive(self):
        g=Gateway(self.path,RouteRegistry({}))
        handle=provision_runtime(gateway=g,resources={},principal=lambda:('NX-CODEX','fixture'),
            cortex_read=lambda *a:None,cortex_send=lambda *a:self.fail('write'),native_send=lambda *a:self.fail('write'),
            grants={},provenance_adapter=self.adapter,provenance_jobs={'bound':self.primary_job()})
        for k in ('provenance','source_revision','archive_sha256','read_native','read_archive','job','claims'):
            with self.assertRaises(PermissionError):
                handle(json.dumps(dict(kind='assessment',operation_id='bound',**{k:'forged'})).encode())
        self.assertEqual(self.calls['native'],0)
        result=json.loads(handle(b'{"kind":"assessment","operation_id":"bound"}'))
        self.assertEqual(result['sources'][0]['native_id'],'n-primary')

    def test_A07_unrelated_duplicate_and_missing_endpoint_roles(self):
        for mutate in (
            lambda j:j['roles'].append(copy.deepcopy(j['roles'][1])),
            lambda j:j['roles'].append(dict(role='unrelated',native_id='n-primary')),
            lambda j:j['roles'].pop(),
            lambda j:j['expected_sources'].append(dict(j['expected_sources'][0])),
            lambda j:j['expected_sources'].append(dict(source_id='extra',revision='r1',archive_sha256='a'*64,
                                                        source_class='documentary_source'))):
            j=copy.deepcopy(self.job);mutate(j)
            with self.assertRaises(ProvenanceHeld):self.adapter.verify_inputs(j)

    def test_A08_english_adoption_dates_literal_spans_and_source_unchanged(self):
        before=copy.deepcopy(self.archives);r=self.adapter.assess('A8',self.job)
        self.assertEqual((r['timeline']['left']['iso'],r['timeline']['right']['iso']),('2023-10-02','2025-09-30'))
        self.assertEqual(r['timeline']['left']['literal'],'2 October 2023')
        self.assertEqual(r['timeline']['right']['literal'],'30 September 2025')
        self.assertEqual(before,self.archives)
        self.assertEqual(r['timeline']['left']['source_sha256'],sha(before['s-left|r1']['text']))

    def test_A09_invalid_ambiguous_and_partial_dates_rejected(self):
        for literal in ('31 February 2023','2/10/2023','October 2 2023','2 Oct 2023','2 October 0000','2023'):
            source=VerifiedSource('n','a'*64,'s','r1',sha(literal),literal,'url','documentary_source','ref','exact')
            with self.assertRaises(ProvenanceHeld):parse_adoption_date(source,0,len(literal.encode()))
        text='x2 October 2023'
        source=VerifiedSource('n','a'*64,'s','r1',sha(text),text,'url','documentary_source','ref','exact')
        with self.assertRaises(ProvenanceHeld):parse_adoption_date(source,1,len(text))

    def test_A10_dune_illustrative_undated_and_durable_holds(self):
        r=self.adapter.assess('Dune-contract-synthetic',self.primary_job('fiction_commentary'))
        self.assertEqual(r['timeline']['status'],'HELD_NO_DATE_COMPARISON')
        self.assertEqual(r['assessment']['durable_learning']['reason'],'FICTION_NOT_EMPIRICAL_EVIDENCE')
        self.assertEqual(r['durable_learning'],'HELD')

    def test_A11_haiti_chronology_only_and_publication_hold(self):
        r=self.adapter.assess('Haiti-contract-synthetic',self.job)
        self.assertEqual(r['timeline']['order'],'before')
        self.assertEqual(r['timeline']['relation'],'chronology_only')
        self.assertEqual(r['timeline']['causal_inference'],'NOT_ESTABLISHED')
        self.assertEqual(r['timeline']['durable_publication'],'HELD')
        j=copy.deepcopy(self.job);j['comparison']['relation']='causal'
        with self.assertRaises(ProvenanceHeld):self.adapter.assess('bad-causal',j)

    def test_A12_exact_replay_deterministic_no_provider_effects(self):
        first=self.adapter.assess('replay',self.job);second=self.make_adapter().assess('replay',self.job)
        self.assertEqual(first,second);self.assertEqual(self.calls['writes'],0)
        with sqlite3.connect(self.path) as c:
            self.assertEqual(c.execute('SELECT count(*) FROM provenance_assessments').fetchone(),(1,))
        changed=copy.deepcopy(self.job);changed['comparison']['left']['start_byte']+=1
        with self.assertRaises(ProvenanceHeld):self.adapter.assess('replay',changed)

    def test_A13_process_interruption_resume_from_verified_inputs(self):
        fixture=Path(self.tmp.name)/'fixture.json'
        fixture.write_text(json.dumps(dict(job=self.job,native=self.native,bindings=self.bindings,archives=self.archives)))
        code="""import json,sys,os
from nexus_sandbox.provenance_adapter import ProvenanceAdapter
from reader_fixture import reader
f=json.load(open(sys.argv[2]))
def archive(id,rev):
 r=dict(f['archives'][id+'|'+rev]);r['raw']=r.pop('text').encode();return r
a=ProvenanceAdapter(journal_path=sys.argv[1],read_native=reader(lambda id:f['native'][id],'native_record'),
 resolve_provenance=reader(lambda id,sha:f['bindings'][id],'provenance_binding'),read_archive=reader(archive,'archive_revision'),after_verified_inputs=lambda:os._exit(73))
a.assess('interrupted',f['job'])
"""
        result=subprocess.run([sys.executable,'-c',code,self.path,str(fixture)],capture_output=True,text=True,env=dict(os.environ,PYTHONPATH=os.pathsep.join(sys.path)))
        self.assertEqual(result.returncode,73,result.stderr)
        with sqlite3.connect(self.path) as c:
            self.assertEqual(c.execute('SELECT state FROM provenance_assessments').fetchone(),('VERIFIED_INPUTS',))
        self.assertEqual(self.adapter.assess('interrupted',self.job),self.make_adapter().assess('interrupted',self.job))
        with sqlite3.connect(self.path) as c:self.assertEqual(c.execute('SELECT count(*) FROM provenance_assessments').fetchone(),(1,))
        self.assertEqual(self.calls['writes'],0)

    def test_A14_protected_exact_historical_lineage_or_unavailable(self):
        specs=[]
        for id,body,state,replacement in [('old','retired synthetic body','retired','new'),('new','current synthetic body','current',None)]:
            version=sha('native version token '+id)
            specs.append(dict(native_id=id,content_sha256=sha(body),native_version_hash=version))
            self.historical[id]=dict(id=id,content=body,state=state,replaced_by=replacement,
                                     native_version_hash=version,citation_ref='native-citation:'+id)
        g=Gateway(self.path,RouteRegistry({}))
        handle=provision_runtime(gateway=g,resources={},principal=lambda:('NX-CODEX','fixture'),
            cortex_read=lambda *a:self.fail('normal current search used'),cortex_send=lambda *a:self.fail('write'),
            native_send=lambda *a:self.fail('write'),grants={},provenance_adapter=self.adapter,
            historical_jobs={'historical1':specs})
        result=json.loads(handle(b'{"kind":"historical_citation","operation_id":"historical1"}'))
        self.assertEqual(result['records'][0]['state'],'retired')
        self.assertEqual(result['records'][1]['content'],'current synthetic body')
        self.assertEqual(self.calls['native'],0)
        original=copy.deepcopy(self.historical['old'])
        for key,value in [('id','wrong'),('content','altered'),('native_version_hash','wrong'),('replaced_by','wrong')]:
            self.historical['old']=dict(original,**{key:value})
            with self.assertRaises(ProvenanceHeld):self.adapter.historical_citations(specs)
        self.historical['old']=None
        self.assertEqual(self.adapter.historical_citations(specs)['status'],'UNAVAILABLE')
        self.assertEqual(self.calls['native'],0);self.assertEqual(self.calls['writes'],0)


if __name__=='__main__':unittest.main()
