from contextlib import closing
from il_fixtures import setup_guard
import test_il_acceptance as acceptance
from nexus_sandbox.mutation_gateway.gateway import Gateway,RouteRegistry,digest
from nexus_sandbox.incremental_learning.receipt_lifecycle import transition,sign,canonical
import sqlite3,unittest
class Adapter(unittest.TestCase):
 def setUp(self):
  self.f=acceptance.Acceptance(); self.f.setUp(); self.addCleanup(self.f.doCleanups)
  self.g=Gateway(self.f.p.parent/'gateway.db',RouteRegistry({'learning.transition':'learning'})); self.target='learning:ledger'
  setup_guard(self.f,self.g)
  self.payload={'receipt':self.f.a,'mac':sign(self.f.a,self.f.key)}
  self.f.payloads['a']=self.payload
  self.args=dict(op='a',target=self.target,worker='w',account='p',epoch=1,route='learning.transition',expected_digest=digest(self.payload))
 def provider(self,p): transition(self.f.p,p['receipt'],p['mac'],self.f.key,self.f.a,checkpoint=self.f.guard.bind('a',p))
 def dispatch(self,**kw): return self.g.dispatch(**(dict(self.args,payload=self.payload,provider=self.provider)|kw))
 def observe(self,op,target):
  self.f.guard.validate(unsettled=True)
  with closing(sqlite3.connect(self.f.p)) as db, db: row=db.execute('SELECT receipt,mac FROM verified_lifecycle WHERE event=?',(op,)).fetchone()
  ok=row==(canonical(self.f.a),self.payload['mac'])
  return dict(operation=op,target=target,digest=digest(self.payload),terminal=ok,attributed=ok,provider_ref='fixture:'+op)
 def test_lost_ack(self):
  def lost(p): self.provider(p); raise RuntimeError('lost acknowledgment')
  with self.assertRaises(RuntimeError): self.dispatch(provider=lost)
  self.assertEqual(self.g.state('a'),('UNCERTAIN',))
  with self.assertRaises(PermissionError): self.dispatch()
  self.g.reconcile(**self.args,observe=self.observe); self.assertEqual(self.g.state('a'),('VERIFIED',))
  with closing(sqlite3.connect(self.f.p)) as db, db: self.assertEqual(db.execute('SELECT count(*) FROM verified_lifecycle').fetchone()[0],1)
 def test_wrong_worker(self):
  with self.assertRaises(PermissionError): self.dispatch(worker='other')
 def test_wrong_route(self):
  with self.assertRaises(PermissionError): self.dispatch(route='forge.ingest')
 def test_wrong_digest(self):
  with self.assertRaises(PermissionError): self.dispatch(expected_digest='wrong')
 def test_competing_custody(self):
  self.dispatch()
  with self.assertRaises(PermissionError): self.g.assign(self.target,'other','p',2)
 def test_bad_readback(self):
  self.dispatch()
  with self.assertRaises(PermissionError): self.g.reconcile(**self.args,observe=lambda *a:{})
  self.assertEqual(self.g.state('a'),('UNCERTAIN',))
 def test_stale_epoch(self):
  self.g.assign(self.target,'w','p',2)
  with self.assertRaises(PermissionError): self.dispatch()
