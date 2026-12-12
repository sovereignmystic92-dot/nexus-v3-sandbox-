from contextlib import closing
from il_fixtures import setup_guard,guarded_put
import unittest,tempfile,sqlite3,hashlib,json
from pathlib import Path
from nexus_sandbox.incremental_learning.receipt_lifecycle import transition,sign
from nexus_sandbox.incremental_learning.verified_consumer import select
from nexus_sandbox.incremental_learning.lifecycle_reference import transition as legacy
class Acceptance(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.p=Path(self.tmp.name)/'ledger.db'; self.key=b'disposable-test-key'; raw=json.dumps({'status':'provisional','analysis':'synthetic'}); self.r=hashlib.sha256(raw.encode()).hexdigest()
  with closing(sqlite3.connect(self.p)) as db, db:
   db.execute('CREATE TABLE revisions(digest TEXT PRIMARY KEY, subject TEXT,parent TEXT,payload TEXT)'); db.execute('INSERT INTO revisions VALUES(?,?,?,?)',(self.r,'test',None,raw))
  setup_guard(self)
  self.a=dict(event='a',revision=self.r,action='approve',reviewer='fixture',grant='fixture',evidence='fixture',scope='test',evaluation='fixture')
 def put(self,a=None,**kw):
  a=a or self.a; guarded_put(self,a,sign(a,self.key),**kw)
 def get(self,scope='test',key=None): return select(self.p,self.r,scope,self.key if key is None else key,checkpoint=self.guard)
 def test_initial(self): self.assertEqual(self.get(),'held')
 def test_legacy(self): legacy(self.p,'old',self.r,'approve',True); self.assertEqual(self.get(),'held')
 def test_approval(self): self.put(); self.assertEqual(self.get(),'advisory_candidate')
 def test_scope(self): self.put(); self.assertEqual(self.get('other'),'held')
 def test_key(self): self.put(); self.assertEqual(self.get(key=b'wrong'),'held')
 def test_replay(self):
  self.put(); self.put();
  with closing(sqlite3.connect(self.p)) as db, db: self.assertEqual(db.execute('SELECT count(*) FROM verified_lifecycle').fetchone()[0],1)
 def test_rollback(self):
  with self.assertRaises(RuntimeError): self.put(fault=True)
  self.assertEqual(self.get(),'held')
 def test_suspend(self): self.put(); self.put(dict(self.a,event='s',action='suspend')); self.assertEqual(self.get(),'held')
 def test_tamper(self):
  self.put()
  with closing(sqlite3.connect(self.p)) as db, db: db.execute("UPDATE verified_lifecycle SET event='altered'")
  self.assertEqual(self.get(),'held')
 def test_superseded(self):
  self.put()
  with closing(sqlite3.connect(self.p)) as db, db: db.execute('INSERT INTO revisions VALUES(?,?,?,?)',('child','test',self.r,'child'))
  self.assertEqual(self.get(),'held')
if __name__=='__main__': unittest.main()
