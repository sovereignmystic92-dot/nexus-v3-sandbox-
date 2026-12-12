"""Explicit close audit works even before Python3.13 SQLite ResourceWarning."""
import sys,sqlite3,unittest,io,json,gc
from unittest.mock import patch
class Tracked(sqlite3.Connection):
 opened=set();closed=set()
 def __init__(self,*a,**k):super().__init__(*a,**k);self.token=len(self.opened)+1;self.opened.add(self.token)
 def close(self):self.closed.add(self.token);return super().close()
original=sqlite3.connect
names=sys.argv[1:];suite=unittest.defaultTestLoader.loadTestsFromNames(names)
def cases(s):
 for c in s:
  if isinstance(c,unittest.TestSuite):yield from cases(c)
  else:yield c.id()
ids=list(cases(suite));assert ids and len(ids)==len(set(ids)),ids
stream=io.StringIO()
with patch.object(sqlite3,'connect',side_effect=lambda *a,**k:original(*a,**dict(k,factory=Tracked))):
 result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite);gc.collect()
print(json.dumps(dict(status='PASSED' if result.wasSuccessful() else 'FAILED',executions=result.testsRun,distinct=len(set(ids)),case_ids=ids,
 connections_opened=len(Tracked.opened),connections_explicitly_closed=len(Tracked.closed),unclosed=len(Tracked.opened-Tracked.closed))))
if not result.wasSuccessful():print(stream.getvalue(),file=sys.stderr)
if not result.wasSuccessful() or Tracked.opened!=Tracked.closed:sys.exit(1)
