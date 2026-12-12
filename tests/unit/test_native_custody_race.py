"""Deterministic synthetic custody interleavings; not native isolation evidence."""
import json
import unittest
from reader_fixture import reader
import test_native_restore_bindings as existing
from nexus_sandbox.mutation_gateway.gateway import transaction
from nexus_sandbox.mutation_gateway.native_bindings import plan_native


class CustodyRaceTests(unittest.TestCase):
    def setUp(self):
        self.host = existing.HostTests()
        self.host.setUp()
        self.addCleanup(self.host.doCleanups)
        self.f = self.host.f
        self.p = self.host.provider()

    def transfer(self):
        self.f.gateway.assign(self.f.res.key(), 'NX-ATLAS', 'other', 2)

    def test_committed_intent_blocks_transfer_before_invoke(self):
        invoke = self.p._invoke
        def interrupted(service, plan, context):
            with transaction(self.f.path) as db:
                self.assertIsNotNone(db.execute('SELECT 1 FROM native_provider_intents').fetchone())
                self.assertEqual(db.execute('SELECT state FROM ops').fetchone(), ('UNCERTAIN',))
            with self.assertRaises(PermissionError):
                self.transfer()
            self.assertEqual(self.f.native_calls, 0)
            return invoke(service, plan, context)
        self.p._invoke = interrupted
        self.assertTrue(self.f.call(self.f.runtime(native_provider=self.p))['complete'])
        self.assertEqual(self.f.native_calls, 1)

    def test_transfer_during_verified_readback_rejected(self):
        self.assertTrue(self.f.call(self.f.runtime(native_provider=self.p))['complete'])
        original = self.p.reader
        def observe(op, target):
            evidence = original(op, target)
            self.transfer()
            return evidence
        self.p.reader = reader(observe, 'native_operation_readback')
        with self.assertRaises(PermissionError):
            self.p.observe('native1', self.f.res.key())
        self.assertEqual(self.f.native_calls, 1)

    def test_uncertain_readback_blocks_transfer_and_recovers(self):
        self.f.not_terminal = True
        self.assertFalse(self.f.call(self.f.runtime(native_provider=self.p))['complete'])
        self.f.not_terminal = False
        original = self.p.reader
        def observe(op, target):
            if self.f.gateway.state(op) == ('UNCERTAIN',):
                with self.assertRaises(PermissionError):
                    self.transfer()
            return original(op, target)
        self.p.reader = reader(observe, 'native_operation_readback')
        self.assertTrue(self.f.call(self.f.runtime(native_provider=self.p))['complete'])
        self.assertEqual(self.f.native_calls, 1)

    def test_old_worker_after_completed_transfer_cannot_read_or_mutate(self):
        handle = self.f.runtime(native_provider=self.p)
        self.assertTrue(self.f.call(handle)['complete'])
        self.transfer()
        with self.assertRaises(PermissionError):
            self.p.observe('native1', self.f.res.key())
        with self.assertRaises(PermissionError):
            self.f.call(handle, 'nexus_read')
        with self.assertRaises(PermissionError):
            self.p.send(self.f.res, plan_native('checkpoint.create', self.f.grants['native1']['payload']),
                        json.loads(self._intent()[0]))
        self.assertEqual(self.f.native_calls, 1)

    def test_lost_ack_blocks_takeover_without_redispatch(self):
        self.f.lost = True
        self.f.not_terminal = True
        handle = self.f.runtime(native_provider=self.p)
        self.assertFalse(self.f.call(handle)['complete'])
        with self.assertRaises(PermissionError):
            self.transfer()
        self.f.not_terminal = False
        self.assertTrue(self.f.call(handle)['complete'])
        self.assertTrue(self.f.call(self.f.runtime(native_provider=self.host.provider()))['complete'])
        self.assertEqual(self.f.native_calls, 1)

    def test_concurrent_exact_reconciliation_accepts_retained_evidence(self):
        self.f.not_terminal = True
        self.assertFalse(self.f.call(self.f.runtime(native_provider=self.p))['complete'])
        self.f.not_terminal = False
        original = self.p.reader
        def observe(op, target):
            evidence = original(op, target)
            context = json.loads(self._intent()[0])
            self.f.gateway.reconcile(op=op, target=target, worker=context['worker'],
                account=context['principal'], epoch=context['epoch'], route=context['route'],
                expected_digest=context['payload_sha256'], observe=lambda *args: evidence)
            return evidence
        self.p.reader = reader(observe, 'native_operation_readback')
        self.assertTrue(self.p.observe('native1', self.f.res.key())['terminal'])
        self.assertEqual(self.f.gateway.state('native1'), ('VERIFIED',))
        self.assertEqual(self.f.native_calls, 1)

    def _intent(self):
        with transaction(self.f.path) as db:
            return db.execute('SELECT context,authorization FROM native_provider_intents').fetchone()

    def test_rebound_operation_during_readback_rejected(self):
        self.assertTrue(self.f.call(self.f.runtime(native_provider=self.p))['complete'])
        original = self.p.reader
        def observe(op, target):
            evidence = original(op, target)
            # Deliberate local corruption, outside supported gateway APIs.
            with transaction(self.f.path) as db:
                db.execute("UPDATE ops SET binding='corrupt' WHERE id=?", (op,))
            return evidence
        self.p.reader = reader(observe, 'native_operation_readback')
        with self.assertRaises(PermissionError):
            self.p.observe('native1', self.f.res.key())
        self.assertEqual(self.f.native_calls, 1)

    def test_removed_intent_during_readback_rejected(self):
        self.assertTrue(self.f.call(self.f.runtime(native_provider=self.p))['complete'])
        original = self.p.reader
        def observe(op, target):
            evidence = original(op, target)
            # Deliberate local corruption, outside supported gateway APIs.
            with transaction(self.f.path) as db:
                db.execute('DELETE FROM native_provider_intents WHERE operation=?', (op,))
            return evidence
        self.p.reader = reader(observe, 'native_operation_readback')
        with self.assertRaises(PermissionError):
            self.p.observe('native1', self.f.res.key())
        self.assertEqual(self.f.native_calls, 1)

    def test_runtime_completion_read_rejects_transfer_inside_reader(self):
        handle = self.f.runtime(native_provider=self.p)
        self.assertTrue(self.f.call(handle)['complete'])
        original = self.p.reader
        def observe(op, target):
            evidence = original(op, target)
            self.transfer()
            return evidence
        self.p.reader = reader(observe, 'native_operation_readback')
        with self.assertRaises(PermissionError):
            self.f.call(handle, 'nexus_read')
        self.assertEqual(self.f.native_calls, 1)
