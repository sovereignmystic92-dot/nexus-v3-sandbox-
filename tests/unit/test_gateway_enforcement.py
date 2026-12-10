import copy
import hashlib
import json
import pathlib
import tempfile
import unittest

from nexus_sandbox.mutation_gateway.configured_runtime import provision_runtime
from nexus_sandbox.mutation_gateway.dispatcher import dispatch_native
from nexus_sandbox.mutation_gateway.gateway import Gateway,RouteRegistry,digest
from nexus_sandbox.mutation_gateway.native_bindings import plan_native
from nexus_sandbox.mutation_gateway.secure_host import Resource,SecureHost


def native(kind):
    n = {'agent_id':'fixture','state':{'fixture':True}}
    if kind=='fact.create':
        n=dict(agent_id='fixture',subject='fixture',text='synthetic',source='source1',quote='synthetic')
    return dict(schema='nexus.native-operation.v1',operation=kind,
                source_bindings=[dict(id='source1',revision='r1',sha256=hashlib.sha256(b'synthetic').hexdigest())],native=n)


class EnforcementTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.g=Gateway(str(pathlib.Path(self.tmp.name)/'journal.db'),RouteRegistry({
            'forge.ingest':'forge','forge.revise':'forge','forge.relationship':'forge',
            'forge.rebuild':'forge','host.create':'cortex'}))
        self.resource=Resource('forge','fixture','target')
        self.identity=['NX-CODEX','fixture-principal'];self.calls=[]
        self.g.assign(self.resource.key(),*self.identity,1)

    def provision(self,**overrides):
        self.grants={'native1':dict(operation='checkpoint.create',target='alias',epoch=1,
                                  payload=native('checkpoint.create'))}
        args=dict(gateway=self.g,resources={'alias':self.resource},principal=lambda:tuple(self.identity),
                  cortex_read=lambda *a:None,cortex_send=lambda *a:self.fail('unexpected Cortex write'),
                  native_send=lambda resource,plan:self.calls.append(plan),grants=self.grants)
        args.update(overrides)
        return provision_runtime(**args)

    def request(self,**overrides):
        return json.dumps(dict(kind='native',operation_id='native1',**overrides)).encode()

    def test_registered_native_dispatch_once(self):
        handle=self.provision();handle(self.request())
        self.assertEqual(self.calls[0]['method'],'checkpoint_save')
        self.assertEqual(self.g.state('native1'),('UNCERTAIN',))
        with self.assertRaises(PermissionError):handle(self.request())
        self.assertEqual(len(self.calls),1)

    def test_worker_cannot_supply_any_host_capability(self):
        handle=self.provision()
        for field in ('principal','principal_callback','native_send','provider','provider_ports',
                      'resources','resolve','secure_host','authorization','grants','epoch','target','payload'):
            with self.subTest(field=field),self.assertRaises(PermissionError):
                handle(self.request(**{field:'replacement'}))
        with self.assertRaises(PermissionError):handle({'kind':'native','operation_id':'native1'})
        with self.assertRaises(TypeError):handle(self.request(),principal=lambda:('fake','fake'))
        self.assertEqual(self.calls,[])

    def test_legacy_route_and_unregistered_operations_denied(self):
        handle=self.provision()
        for value in ({'kind':'cortex_create','operation_id':'native1'},
                      {'kind':'native','operation_id':'host.update'},
                      {'kind':'supervised','operation_id':'native1'},
                      {'kind':'recovery.append','operation_id':'native1'}):
            with self.assertRaises(PermissionError):handle(json.dumps(value).encode())
        self.assertEqual(self.calls,[])

    def test_caller_mutation_of_registry_or_binding_does_not_reconfigure(self):
        resources={'alias':self.resource}
        handle=self.provision(resources=resources)
        self.grants['native1']['payload']['operation']='fact.create'
        self.grants['native1']['payload']['native']['agent_id']='changed'
        resources['alias']=Resource('forge','wrong','wrong')
        handle(self.request())
        self.assertEqual(self.calls[0]['method'],'checkpoint_save')
        self.assertEqual(self.calls[0]['arguments']['agent_id'],'fixture')

    def test_fact_cannot_use_checkpoint_authorization_or_reverse(self):
        for authorized,attempt in (('checkpoint.create','fact.create'),('fact.create','checkpoint.create')):
            with self.subTest(authorized=authorized):
                host=SecureHost(self.g,lambda a:self.resource,lambda:tuple(self.identity),
                                lambda *a:self.fail('substitution reached provider'))
                p=native(authorized)
                host.authorize(authorized,self.resource,*self.identity,1,'forge.ingest',p)
                with self.assertRaises(PermissionError):
                    dispatch_native(secure_host=host,operation=attempt,op=authorized,
                                    target='alias',epoch=1,payload=p)
                # Changing both kind and args still cannot use the old exact intent.
                with self.assertRaises(PermissionError):
                    dispatch_native(secure_host=host,operation=attempt,op=authorized,
                                    target='alias',epoch=1,payload=native(attempt))
                self.assertIsNone(self.g.state(authorized))

    def test_conflicting_worker_and_stale_generation_fail_before_send(self):
        handle=self.provision()
        self.identity[0]='NX-CHAT'
        with self.assertRaises(PermissionError):handle(self.request())
        self.identity[0]='NX-CODEX'
        self.g.assign(self.resource.key(),*self.identity,2)
        with self.assertRaises(PermissionError):handle(self.request())
        self.assertEqual(self.calls,[])

    def test_lost_ack_and_interruption_never_retry_or_transfer(self):
        def lose(resource,plan):
            self.calls.append(plan);raise TimeoutError('lost acknowledgment')
        handle=self.provision(native_send=lose)
        with self.assertRaises(TimeoutError):handle(self.request())
        with self.assertRaises(PermissionError):handle(self.request())
        with self.assertRaises(PermissionError):self.g.assign(self.resource.key(),'NX-ATLAS','fixture-principal',2)
        reopened=self.provision(native_send=lose)
        with self.assertRaises(PermissionError):reopened(self.request())
        self.assertEqual(len(self.calls),1)

    def test_duplicate_keys_and_nonfinite_data_rejected(self):
        handle=self.provision()
        for raw in (b'{"kind":"native","kind":"supervised","operation_id":"native1"}',
                    b'{"kind":"native","operation_id":NaN}'):
            with self.assertRaises(PermissionError):handle(raw)

    def test_exact_native_plans_and_revision_hold(self):
        self.assertEqual(plan_native('fact.create',native('fact.create'))['method'],'memory_add')
        p=native('fact.revise');p['native']=dict(agent_id='fixture',action='update',target='exact-id',
                target_type='id',text='synthetic2',source='source2',quote='synthetic2')
        p['source_bindings'].append(dict(id='source1',revision='r2',sha256='b'*64))
        plan=plan_native('fact.revise',p)
        self.assertEqual((plan['method'],plan['profile']),('memory_reflect','core'))
        p['native']['target_type']='text'
        with self.assertRaises(PermissionError):plan_native('fact.revise',p)
        p=native('graph.relationship');p['native']=dict(index='fixture',nodes=[dict(id='node1',attributes=
                dict(source_id='source1',source_revision='r1',source_sha256=p['source_bindings'][0]['sha256']))],
                edges=[dict(**{'from':'node1','to':'node1'},relation_type='synthetic')])
        self.assertEqual(plan_native('graph.relationship',p)['method'],'inject_knowledge_graph')
        p=native('index.rebuild');p['native']=dict(index='fixture',docs='/disposable/docs',
                                                 projected_files={},model='bge-m3')
        self.assertEqual(plan_native('index.rebuild',p)['transport'],'cli')

    def test_configured_supervised_uses_actual_gate_and_gateway(self):
        import test_quality_supervised_host
        f=test_quality_supervised_host.QualitySupervisedHostTests();f.setUp();self.addCleanup(f.doCleanups)
        r=Resource('cortex','owner','fixture');self.g.assign(r.key(),'NX-CODEX','owner',1)
        self.identity[:]=['NX-CODEX','owner']
        args=dict(journal_path=str(f.path),prepared=f.prepared,source_page=f.page,source_sha256=f.sha,
                  output_name='fixture',analysis=f.analysis,expected_owner='owner',allow_create=True,analysis_gate=f.gate)
        jobs={'super1':dict(target='output',epoch=1,arguments=args,
                           payload=dict(name='fixture',content=f.desired,expected_owner='owner'))}
        handle=self.provision(resources={'output':r},grants={},supervised_jobs=jobs,cortex_read=f.request,
                              cortex_send=lambda resource,p:f.request('cortex_create',p))
        request=json.dumps(dict(kind='supervised',operation_id='super1')).encode()
        result=json.loads(handle(request));self.assertEqual(result['create_requests'],1)
        self.assertEqual(self.g.state('super1'),('UNCERTAIN',))
        self.assertEqual(json.loads(handle(request))['create_requests'],0)
        self.assertEqual(f.calls.count('cortex_create'),1)

    def test_pr397_assessment_compatibility_has_no_write_path(self):
        text='A synthetic illustrative source.'
        envelope=dict(document_id='fixture',source_revision='r1',
                      expected_sha256=hashlib.sha256(text.encode()).hexdigest(),transcript=text,
                      source_url='https://app.notion.com/p/synthetic')
        claims={'one':dict(segment_id='seg-0001',assertion='A bounded synthetic illustration.',
                          domain_id='gov_coordination',claim_type='scenario',systemic_role='resilience_factor',
                          confidence_level='unassessed',confidence_rationale='Synthetic.')}
        jobs={'assessment1':dict(envelope=envelope,claims=claims,source_class='fiction_commentary')}
        handle=self.provision(grants={},assessments=jobs)
        import importlib.util
        if importlib.util.find_spec('nexus_sandbox.combined_knowledge') is None:
            with self.assertRaises(ModuleNotFoundError):
                handle(json.dumps(dict(kind='assessment',operation_id='assessment1')).encode())
            self.assertEqual(self.calls,[])
            return
        r=json.loads(handle(json.dumps(dict(kind='assessment',operation_id='assessment1')).encode()))
        self.assertEqual(r['durable_learning']['status'],'HELD')
        self.assertEqual(r['timeline']['status'],'HELD_NO_DATE_COMPARISON')
        self.assertEqual(r['provider_writes'],0);self.assertEqual(self.calls,[])
        from test_combined_knowledge import CombinedTests
        f=CombinedTests();f.setUp()
        dated={'dated1':dict(envelope=f.env,claims=f.claims,source_class='documentary_source',
                 temporal=dict(left=f.left,right=f.right,relation='chronology_only',supporting_sources=[]))}
        dated_handle=self.provision(grants={},assessments=dated)
        result=json.loads(dated_handle(json.dumps(dict(kind='assessment',operation_id='dated1')).encode()))
        self.assertEqual(result['timeline']['status'],'COMPARISON_PREPARED')
        self.assertEqual(result['durable_learning']['status'],'HELD')
        self.assertEqual(self.calls,[])


if __name__=='__main__':unittest.main()
