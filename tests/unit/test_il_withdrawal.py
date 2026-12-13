"""Disposable source-policy checks; no native/provider authority is implied."""
import json
import hashlib
import os
import subprocess
import sys
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

import test_il_acceptance as original
from il_fixtures import setup_guard
from reader_fixture import reader
from nexus_sandbox.incremental_learning.verified_consumer import select


class WithdrawalTests(unittest.TestCase):
    def setUp(self):
        self.f = original.Acceptance()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.f.put()
        self.policy = Path(self.f.tmp.name) / 'source-policy.db'
        with closing(sqlite3.connect(self.policy)) as db, db:
            db.execute('CREATE TABLE policy(source TEXT PRIMARY KEY,allowed INTEGER)')
            db.executemany('INSERT INTO policy VALUES(?,1)', [('withdrawn',), ('control',)])
        self.install(self.f.guard)

    def allowed(self, value):
        with closing(sqlite3.connect(self.policy)) as db, db:
            db.execute('UPDATE policy SET allowed=? WHERE source=?', (value, 'withdrawn'))

    def install(self, guard, source='withdrawn', hook=None):
        def authorize(q):
            if hook:
                hook(q)
            with closing(sqlite3.connect(self.policy)) as db:
                allowed = db.execute('SELECT allowed FROM policy WHERE source=?', (source,)).fetchone()[0]
            return dict(binding=q, allowed=bool(allowed), grant_ref='synthetic-current-source-grant',
                        complete=True, evidence_closure_sha256='a' * 64)
        guard.evidence_authority = reader(authorize, 'learning_evidence_authority')

    def test_source_withdrawn_reviewer_remains_allowed(self):
        self.assertEqual(self.f.get(), 'advisory_candidate')
        self.allowed(0)
        self.assertTrue(self.f.review_allowed)
        self.assertEqual(self.f.get(), 'held')

    def test_previous_selection_does_not_authorize_later_use(self):
        selected = self.f.get()
        self.assertEqual(selected, 'advisory_candidate')
        self.allowed(0)
        self.assertEqual(self.f.get(), 'held')  # Revalidate at the use boundary.

    def test_fresh_guard_does_not_cache_source_authorization(self):
        self.allowed(0)
        old = self.f.guard
        from nexus_sandbox.incremental_learning.checkpoint import CheckpointGuard
        guard = CheckpointGuard(path=self.f.p, gateway=self.f.g, binding=old.binding,
                                authority=old.authority, observe=old.reader,
                                reviewer_authority=old.reviewer_authority)
        self.install(guard)
        self.assertEqual(select(self.f.p, self.f.r, 'test', self.f.key, checkpoint=guard), 'held')

    def test_unaffected_control_stays_available(self):
        self.allowed(0)
        self.assertEqual(self.f.get(), 'held')
        from il_fixtures import guarded_put
        from nexus_sandbox.incremental_learning.receipt_lifecycle import sign
        raw = json.dumps(dict(status='provisional', analysis='unaffected synthetic lesson'))
        revision = hashlib.sha256(raw.encode()).hexdigest()
        control = SimpleNamespace(p=Path(self.f.tmp.name)/'control.db', key=self.f.key)
        with closing(sqlite3.connect(control.p)) as db, db:
            db.execute('CREATE TABLE revisions(digest TEXT PRIMARY KEY,subject TEXT,parent TEXT,payload TEXT)')
            db.execute('INSERT INTO revisions VALUES(?,?,?,?)', (revision,'control',None,raw))
        setup_guard(control, target='learning:control', authority_name='control-authority.db')
        receipt = dict(self.f.a, event='control', revision=revision)
        guarded_put(control, receipt, sign(receipt,control.key))
        self.install(control.guard, source='control')
        self.assertNotEqual(revision,self.f.r)
        self.assertEqual(select(control.p,revision,'test',control.key,checkpoint=control.guard), 'advisory_candidate')

    def test_missing_evidence_authority_is_held(self):
        self.f.guard.evidence_authority = None
        self.assertEqual(self.f.get(), 'held')

    def test_plain_callback_cannot_replace_authenticated_reader(self):
        self.f.guard.evidence_authority = lambda q: dict(binding=q, allowed=True)
        self.assertEqual(self.f.get(), 'held')

    def test_wrong_revision_binding_is_held(self):
        self.f.guard.evidence_authority = reader(lambda q: dict(binding=dict(q, revision='wrong'),
            allowed=True, grant_ref='fixture', complete=True, evidence_closure_sha256='a' * 64),
            'learning_evidence_authority')
        self.assertEqual(self.f.get(), 'held')

    def test_incomplete_evidence_closure_is_held(self):
        self.f.guard.evidence_authority = reader(lambda q: dict(binding=q, allowed=True,
            grant_ref='fixture', complete=False, evidence_closure_sha256='a' * 64),
            'learning_evidence_authority')
        self.assertEqual(self.f.get(), 'held')

    def test_withdrawal_during_final_checkpoint_read_is_held(self):
        calls = []
        def observe(ledger):
            calls.append(ledger)
            if len(calls) == 3:
                self.allowed(0)
            return self.f.authority.read(ledger)
        self.f.guard.authority.reader = reader(observe, 'learning_checkpoint_authority')
        self.assertEqual(self.f.get(), 'held')

    def test_custody_change_during_source_authorization_is_held(self):
        self.install(self.f.guard, hook=lambda q: self.f.g.assign(self.f.target, 'other', 'other', 2))
        self.assertEqual(self.f.get(), 'held')

    def test_fresh_process_reuses_current_policy_not_previous_selection(self):
        self.assertEqual(self.f.get(),'advisory_candidate')
        self.allowed(0)
        program = '''
import sys,sqlite3
from pathlib import Path
from types import SimpleNamespace
from contextlib import closing
from il_fixtures import setup_guard
from reader_fixture import reader
from nexus_sandbox.incremental_learning.verified_consumer import select
f=SimpleNamespace(p=Path(sys.argv[1]),key=b'disposable-test-key')
setup_guard(f)
def evidence(q):
 with closing(sqlite3.connect(sys.argv[3])) as db:
  allowed=db.execute("SELECT allowed FROM policy WHERE source='withdrawn'").fetchone()[0]
 return dict(binding=q,allowed=bool(allowed),complete=True,grant_ref='synthetic-current-source-grant',evidence_closure_sha256='a'*64)
f.guard.evidence_authority=reader(evidence,'learning_evidence_authority')
print(select(f.p,sys.argv[2],'test',f.key,checkpoint=f.guard))
'''
        root=Path(__file__).resolve().parents[2]
        env=dict(os.environ,PYTHONPATH=os.pathsep.join((str(root/'src'),str(root/'tests/unit'))))
        result=subprocess.run([sys.executable,'-c',program,str(self.f.p),self.f.r,str(self.policy)],
                              env=env,capture_output=True,text=True,check=True)
        self.assertEqual(result.stdout.strip(),'held')
        self.assertEqual(result.stderr,'')

    def test_unavailable_source_authority_is_held(self):
        def unavailable(q):raise OSError('synthetic authority unavailable')
        self.f.guard.evidence_authority=reader(unavailable,'learning_evidence_authority')
        self.assertEqual(self.f.get(),'held')

    def test_changed_closure_between_checks_is_held(self):
        calls=[]
        def evidence(q):
            calls.append(q)
            return dict(binding=q,allowed=True,complete=True,grant_ref='fixture',
                        evidence_closure_sha256=('a' if len(calls)==1 else 'b')*64)
        self.f.guard.evidence_authority=reader(evidence,'learning_evidence_authority')
        self.assertEqual(self.f.get(),'held')

    def test_same_principal_evidence_reader_is_held(self):
        self.f.guard.evidence_authority.principal='p'
        self.assertEqual(self.f.get(),'held')

    def test_source_policy_denial_does_not_rewrite_history_or_checkpoint(self):
        before=self.f.p.read_bytes(),self.f.authority.read('synthetic-ledger')
        self.allowed(0)
        self.assertEqual(self.f.get(),'held')
        self.assertEqual((self.f.p.read_bytes(),self.f.authority.read('synthetic-ledger')),before)

    def test_reinstated_access_does_not_duplicate_learning_effect(self):
        self.allowed(0)
        self.assertEqual(self.f.get(),'held')
        self.allowed(1)
        self.assertEqual(self.f.get(),'advisory_candidate')
        with closing(sqlite3.connect(self.f.p)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM verified_lifecycle').fetchone(),(1,))
        self.assertEqual(self.f.authority.read('synthetic-ledger')['state']['generation'],1)

    def test_empty_grant_or_invalid_closure_is_held(self):
        for field,value in [('grant_ref',''),('evidence_closure_sha256','not-a-digest')]:
            with self.subTest(field=field):
                def evidence(q):
                    grant=dict(binding=q,allowed=True,complete=True,grant_ref='fixture',evidence_closure_sha256='a'*64)
                    grant[field]=value
                    return grant
                self.f.guard.evidence_authority=reader(evidence,'learning_evidence_authority')
                self.assertEqual(self.f.get(),'held')

