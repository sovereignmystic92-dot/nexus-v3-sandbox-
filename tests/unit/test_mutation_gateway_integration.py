import concurrent.futures
import copy
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

from nexus_sandbox.mutation_gateway.gateway import Gateway, RouteRegistry, digest, transaction
from nexus_sandbox.mutation_gateway.secure_host import Resource, SecureHost
from nexus_sandbox.mutation_gateway.disaster_recovery import RecoveryBatches
from nexus_sandbox.mutation_gateway.dispatcher import dispatch_native, execute_gateway_supervised


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = str(pathlib.Path(self.temp.name) / 'journal.db')
        self.r = Resource('forge', 'disposable', 'recovery-destination')
        self.principal = ['NX-CODEX', 'fixture-principal']
        self.sent = []
        self.g = Gateway(self.path, RouteRegistry({'recovery.append': 'forge'}))
        self.g.assign(self.r.key(), *self.principal, 1)
        self.host = SecureHost(self.g, lambda a: self.r, lambda: tuple(self.principal), self.send)
        self.b = RecoveryBatches(self.host, self.r, 'recovery-destination')
        self.row = dict(id='synthetic-1', name='Synthetic', content='α\nExact', version=1,
                        archived=True, dependencies=[], owner='fixture', default_assignee=None,
                        parent=None, inherit_permissions=False, created_at='fixture', updated_at='fixture')
        self.raw = json.dumps([self.row], ensure_ascii=False).encode()

    def send(self, resource, route, payload):
        self.sent.append(copy.deepcopy(payload))

    def stage(self, **overrides):
        args = dict(op='op1', batch_id='B1', previous='', cursor='cursor1', raw=self.raw, count=1, epoch=1)
        args.update(overrides)
        return self.b.stage(**args)

    def evidence(self, op, target):
        return dict(raw=self.raw, previous='', terminal=True, attributed=True,
                    operation=op, target=target, digest=digest(self.sent[0]), provider_ref='disposable:row1')

    def test_complete_and_exactly_once_checkpoint(self):
        self.stage(); self.b.dispatch('op1'); self.b.verify('op1', self.evidence)
        self.assertEqual(self.b.accept('op1'), 'B1')
        with self.assertRaises(PermissionError): self.b.accept('op1')
        with self.assertRaises(PermissionError): self.b.dispatch('op1')
        self.assertEqual(len(self.sent), 1)

    def test_lost_ack_fresh_journal_recovery(self):
        self.stage()
        def lost(*args):
            self.send(*args)
            raise TimeoutError('lost acknowledgment')
        self.host.send = lost
        with self.assertRaises(TimeoutError): self.b.dispatch('op1')
        with self.assertRaises(PermissionError): self.b.dispatch('op1')
        g = Gateway(self.path, self.g.registry)
        h = SecureHost(g, lambda a: self.r, lambda: tuple(self.principal), self.send)
        reopened = RecoveryBatches(h, self.r, 'recovery-destination')
        reopened.verify('op1', self.evidence); reopened.accept('op1')
        self.assertEqual(len(self.sent), 1)

    def test_partial_readback_and_unknown_are_held(self):
        self.stage(); self.b.dispatch('op1')
        for raw in (b'[]', self.raw + b' '):
            def partial(op, target):
                return dict(self.evidence(op, target), raw=raw)
            with self.assertRaises(PermissionError): self.b.verify('op1', partial)
        self.assertEqual(self.b._load('op1')[2], 'UNCERTAIN')
        with self.assertRaises(PermissionError): self.b.accept('op1')
        with self.assertRaises(PermissionError): self.g.assign(self.r.key(), 'other', 'fixture-principal', 2)

    def test_conflicting_batch_and_wrong_predecessor(self):
        with self.assertRaises(PermissionError): self.stage(previous='wrong')
        self.stage()
        with self.assertRaises(PermissionError): self.stage(op='op2', batch_id='B2')

    def test_duplicate_ids_conflicting_versions_and_missing_archived(self):
        for rows in ([self.row, self.row], [self.row, dict(self.row, version=2)],
                     [{k:v for k,v in self.row.items() if k != 'archived'}]):
            with self.assertRaises(ValueError): self.stage(raw=json.dumps(rows).encode(), count=len(rows))

    def test_count_and_stale_generation(self):
        with self.assertRaises(ValueError): self.stage(count=2)
        with self.assertRaises(PermissionError): self.stage(epoch=0)

    def test_wrong_worker_and_changed_payload(self):
        self.stage(); payload, _, _ = self.b._load('op1')
        self.principal[0] = 'NX-CHAT'
        with self.assertRaises(PermissionError): self.b.dispatch('op1')
        self.assertEqual(self.sent, [])
        self.principal[0] = 'NX-CODEX'
        with self.assertRaises(PermissionError):
            self.host.dispatch(op='op1', target='recovery-destination', epoch=1,
                               route='recovery.append', payload=dict(payload, raw_utf8='[]'))

    def test_wrong_destination(self):
        self.stage(); self.host.resolve = lambda a: Resource('forge', 'disposable', 'wrong')
        with self.assertRaises(PermissionError): self.b.dispatch('op1')
        self.assertEqual(self.sent, [])

    def test_simultaneous_dispatch_one_effect(self):
        self.stage()
        def attempt(_):
            try: self.b.dispatch('op1'); return True
            except PermissionError: return False
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            results = list(pool.map(attempt, range(8)))
        self.assertEqual(sum(results), 1); self.assertEqual(len(self.sent), 1)

    def test_no_baseline_duplicate_after_accept(self):
        self.stage(); self.b.dispatch('op1'); self.b.verify('op1', self.evidence); self.b.accept('op1')
        with self.assertRaises(PermissionError): self.stage(op='op2', batch_id='B2', previous='B1')

    def test_interruption_before_append_holds(self):
        self.stage(); self.host.send = lambda *a: (_ for _ in ()).throw(RuntimeError('before append'))
        with self.assertRaises(RuntimeError): self.b.dispatch('op1')
        with self.assertRaises(PermissionError): self.b.dispatch('op1')
        self.assertEqual(self.sent, [])

    def test_direct_request_override_denied(self):
        with self.assertRaises(PermissionError):
            execute_gateway_supervised(secure_host=self.host, read=None, permit=None, request=lambda *a:None)

    def test_native_route_separation(self):
        with self.assertRaises(PermissionError):
            dispatch_native(secure_host=self.host, operation='checkpoint.recover', op='x',
                            target='x', epoch=1, payload={})

    def test_fresh_process_observes_uncertain_and_exact_bytes(self):
        self.stage(); self.b.dispatch('op1')
        code = """import sqlite3,sys,json
from nexus_sandbox.mutation_gateway.gateway import Gateway,RouteRegistry
g=Gateway(sys.argv[1],RouteRegistry({'recovery.append':'forge'}))
assert g.state('op1')==('UNCERTAIN',)
with sqlite3.connect(sys.argv[1]) as c:
 row=c.execute('SELECT raw,state FROM dr_batches WHERE op=?',('op1',)).fetchone()
 assert row[0]==bytes.fromhex(sys.argv[2]) and row[1]=='DISPATCHED'
print('fresh-process readback matched')
"""
        r = subprocess.run([sys.executable, '-c', code, self.path, self.raw.hex()],
                           check=True, capture_output=True, text=True)
        self.assertIn('matched', r.stdout)

    def test_terminal_and_attribution_required(self):
        self.stage(); self.b.dispatch('op1')
        for key in ('terminal', 'attributed'):
            with self.assertRaises(PermissionError):
                self.b.verify('op1', lambda op,t:dict(self.evidence(op,t), **{key:False}))

    def test_interruption_between_gateway_and_batch_verification(self):
        self.stage(); self.b.dispatch('op1')
        payload, _, _ = self.b._load('op1')
        evidence = self.evidence('op1', self.r.key())
        del evidence['raw']; del evidence['previous']
        self.g.reconcile(op='op1', target=self.r.key(), worker=self.principal[0],
                         account=self.principal[1], epoch=1, route='recovery.append',
                         expected_digest=digest(payload), observe=lambda *a:evidence)
        self.b.verify('op1', self.evidence); self.b.accept('op1')
        self.assertEqual(len(self.sent),1)

    def test_native_dispatch_uses_original_host_intent(self):
        self.g.registry = RouteRegistry({'forge.ingest':'forge'})
        payload = dict(schema='nexus.native-operation.v1',operation='fact.create',
                       source_bindings=[dict(id='fixture',revision='r1',sha256='a'*64)],
                       native=dict(agent_id='fixture',subject='fixture',text='synthetic',source='fixture',quote='synthetic'))
        self.host.authorize('native1', self.r, *self.principal, 1, 'forge.ingest', payload)
        dispatch_native(secure_host=self.host, operation='fact.create', op='native1',
                        target='recovery-destination', epoch=1, payload=payload)
        self.assertEqual(self.g.state('native1'), ('UNCERTAIN',))
        with self.assertRaises(PermissionError):
            dispatch_native(secure_host=self.host, operation='fact.create', op='native1',
                            target='recovery-destination', epoch=1, payload=payload)

    def test_actual_supervised_entrypoint_preserves_gate_and_single_create(self):
        import test_quality_supervised_host
        from nexus_sandbox.mutation_gateway.cortex_bridge import Permit
        f = test_quality_supervised_host.QualitySupervisedHostTests()
        f.setUp()
        self.addCleanup(f.doCleanups)
        r = Resource('cortex', 'owner', 'fixture')
        g = Gateway(str(pathlib.Path(self.temp.name)/'supervised-gateway.db'),
                    RouteRegistry({'host.create':'cortex'}))
        g.assign(r.key(), 'NX-CODEX', 'owner', 1)
        host = SecureHost(g, lambda a:r, lambda:('NX-CODEX','owner'),
                          lambda resource,route,payload:f.request('cortex_create',payload))
        payload = dict(name='fixture', content=f.desired, expected_owner='owner')
        host.authorize('supervised1', r, 'NX-CODEX', 'owner', 1, 'host.create', payload)
        permit = Permit('supervised1', 'fixture', 1, 'host.create', digest(payload))
        args = dict(secure_host=host, read=f.request, permit=permit, journal_path=f.path,
                    prepared=f.prepared, source_page=f.page, source_sha256=f.sha,
                    output_name='fixture', analysis=f.analysis, expected_owner='owner',
                    allow_create=True, analysis_gate=f.gate)
        result = execute_gateway_supervised(**args)
        self.assertEqual(result['analysis_evidence_status'], 'STRUCTURAL_READBACK_MATCHED')
        self.assertEqual(g.state('supervised1'), ('UNCERTAIN',))
        result = execute_gateway_supervised(**dict(args, allow_create=False))
        self.assertEqual(result['create_requests'], 0)
        self.assertEqual(f.calls.count('cortex_create'), 1)


if __name__ == '__main__':
    unittest.main()
