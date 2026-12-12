"""Disposable adapters only; not native Gray Matter or independent admin custody."""
import copy,json,sqlite3,tempfile,unittest,subprocess,sys,os
from contextlib import closing
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from reader_fixture import reader
from nexus_sandbox.runtime_checkpoint import RuntimeCheckpointAuthority,PrivateCheckpointProvider,GrayMatterPrivateCheckpoint,RuntimeHeld,commitment
from nexus_sandbox.checkpoint_ledger import manifest_hash
from nexus_sandbox.mutation_gateway.gateway import Gateway,RouteRegistry

class RuntimeTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
  self.public_path=self.root/'public.db';self.private_path=self.root/'private.db'
  with closing(sqlite3.connect(self.public_path)) as db,db:db.execute('CREATE TABLE head(id INTEGER PRIMARY KEY,revision TEXT,head TEXT,witness TEXT)');db.execute('INSERT INTO head VALUES(1,NULL,NULL,NULL)');db.execute('CREATE TABLE calls(kind TEXT PRIMARY KEY,n INTEGER)');db.execute("INSERT INTO calls VALUES('cas',0)")
  with closing(sqlite3.connect(self.private_path)) as db,db:db.execute('CREATE TABLE records(key TEXT PRIMARY KEY,record TEXT)');db.execute('CREATE TABLE calls(kind TEXT PRIMARY KEY,n INTEGER)');db.execute("INSERT INTO calls VALUES('create',0)")
  self.binding=dict(stream='a'*64,ledger_id='PRIVATE-LEDGER',worker='NX-CODEX',principal='synthetic-writer',epoch=1)
  self.privacy=True;self.capabilities=['retained_create_once','exact_record_read','operation_attribution'];self.bad_identity=False
  self.private_calls=0;self.cas_calls=0;self.lost_private=False;self.lost_public=False;self.before_public=False;self.fail_private=False
  self.job=dict(expected=dict(revision=None,head=None),state={'PRIVATE-STATE':'sensitive-low-entropy'},salt='11'*32)
  self.g=self.gateway('gateway.db');self.a=self.make()
 def gateway(self,name):
  g=Gateway(self.root/name,RouteRegistry({'orchestrator.create':'runtime-checkpoint'}));g.assign('runtime-checkpoint:'+self.binding['stream'],'NX-CODEX','synthetic-writer',1);return g
 def public(self,stream):
  with closing(sqlite3.connect(self.public_path)) as db:r=db.execute('SELECT revision,head FROM head').fetchone()
  return dict(revision=r[0],head=json.loads(r[1]) if r[1] else None)
 def witness(self,stream):
  with closing(sqlite3.connect(self.public_path)) as db:x=db.execute('SELECT witness FROM head').fetchone()[0]
  return dict(stream=stream,sequence=0 if x is None else json.loads(x)['sequence'],head_sha256=None if x is None else manifest_hash(json.loads(x)))
 def cas(self,stream,expected,head):
  self.cas_calls+=1
  with closing(sqlite3.connect(self.public_path)) as db,db:db.execute("UPDATE calls SET n=n+1 WHERE kind='cas'")
  if self.before_public:raise OSError('synthetic interruption before CAS effect')
  with closing(sqlite3.connect(self.public_path)) as db,db:
   db.execute('BEGIN IMMEDIATE');r=db.execute('SELECT revision FROM head').fetchone()[0]
   if r!=expected:raise PermissionError('synthetic conflict')
   db.execute('UPDATE head SET revision=?,head=?,witness=?',(str(head['sequence']),json.dumps(head),json.dumps(head)))
  if self.lost_public:raise OSError('synthetic lost CAS acknowledgment')
 def create(self,key,record):
  self.private_calls+=1
  with closing(sqlite3.connect(self.private_path)) as db,db:db.execute("UPDATE calls SET n=n+1 WHERE kind='create'")
  if self.fail_private:raise OSError('synthetic missing private result')
  with closing(sqlite3.connect(self.private_path)) as db,db:db.execute('INSERT INTO records VALUES(?,?)',(key,json.dumps(record)))
  if self.lost_private:raise OSError('synthetic lost private acknowledgment')
 def read_private(self,key):
  with closing(sqlite3.connect(self.private_path)) as db:r=db.execute('SELECT record FROM records WHERE key=?',(key,)).fetchone()
  if not r:raise OSError('synthetic missing private record')
  doc=json.loads(r[0]);return dict(binding=dict(self.provider_binding,service='wrong') if self.bad_identity else self.provider_binding,key=key,record=doc,operation=doc['manifest']['operation'],terminal=True,attributed=True,provider_ref='synthetic:'+key)
 def make(self,g=None,jobs=None):
  self.provider_binding=dict(service='synthetic-private',engine_sha256='b'*64,namespace='PRIVATE-NAMESPACE')
  assessment=dict(id='synthetic-Atlas-assessment',revision='1',sha256='c'*64,assessor='synthetic-assessor')
  provider=PrivateCheckpointProvider(**self.provider_binding,assessment=assessment,
   catalog=reader(lambda b:dict(binding=b,capabilities=self.capabilities),'runtime_private_catalog'),
   privacy=reader(lambda b:dict(binding=b,assessment=assessment,approved=self.privacy,isolated=True,public_policy='commitments_only',evidence_ref='synthetic-Atlas-assessment'),'runtime_private_privacy'),
   read=reader(self.read_private,'runtime_private_record'),create=self.create)
  return RuntimeCheckpointAuthority(gateway=g or self.g,principal=lambda:('NX-CODEX','synthetic-writer'),binding=self.binding,
   public_read=reader(self.public,'runtime_public_head'),public_cas=self.cas,witness=reader(self.witness,'runtime_checkpoint_witness'),private=provider,jobs=jobs or {'one':self.job})
 def test_advancement_and_exact_replay_once(self):
  r=self.a.execute('one');self.assertEqual(r,dict(version=1,state=self.job['state']));self.assertEqual(self.a.execute('one'),r)
  self.assertEqual((self.private_calls,self.cas_calls),(1,1));self.assertEqual(self.a.read('PRIVATE-LEDGER'),r)
 def test_public_contains_only_sanitized_commitments(self):
  self.a.execute('one');text=json.dumps(self.public('a'*64));self.assertNotIn('PRIVATE',text);self.assertNotIn('sensitive',text);self.assertNotIn('11'*32,text)
 def test_salted_commitments_differ_and_scope_is_bound(self):
  m=dict(private='low-entropy');self.assertNotEqual(commitment(m,b'1'*32),commitment(m,b'2'*32))
  with self.assertRaises(ValueError):commitment(m,b'short')
 def test_missing_privacy_assessment_blocks_without_mutation(self):
  self.privacy=False
  with self.assertRaises(PermissionError):self.a.execute('one')
  self.assertEqual((self.private_calls,self.cas_calls),(0,0))
 def test_native_capability_not_assumed(self):
  self.capabilities=['checkpoint_save','checkpoint_resume']
  with self.assertRaises(PermissionError):self.a.execute('one')
  self.assertEqual(self.private_calls,0)
 def test_lost_private_ack_recovers_without_second_create(self):
  self.lost_private=True;self.assertEqual(self.a.execute('one')['version'],1);self.assertEqual(self.private_calls,1)
 def test_lost_public_ack_recovers_without_second_cas(self):
  self.lost_public=True;self.assertEqual(self.a.execute('one')['version'],1);self.assertEqual(self.cas_calls,1)
 def test_interruption_before_public_effect_never_retries_cas(self):
  self.before_public=True
  with self.assertRaises(PermissionError):self.a.execute('one')
  self.before_public=False
  with self.assertRaises(PermissionError):self.make().execute('one')
  self.assertEqual((self.private_calls,self.cas_calls),(1,1));self.assertEqual(self.g.state('one'),('UNCERTAIN',))
 def test_uncertain_private_absence_does_not_retry(self):
  self.fail_private=True
  with self.assertRaises(Exception):self.a.execute('one')
  self.fail_private=False
  with self.assertRaises(Exception):self.make().execute('one')
  self.assertEqual((self.private_calls,self.cas_calls),(1,0))
 def test_wrong_private_provider_identity_rejected(self):
  self.a.execute('one');self.bad_identity=True
  with self.assertRaises(PermissionError):self.a.read('PRIVATE-LEDGER')
 def test_manifest_substitution_rejected(self):
  self.a.execute('one')
  with closing(sqlite3.connect(self.private_path)) as db,db:
   row=db.execute('SELECT key,record FROM records').fetchone();r=json.loads(row[1]);r['manifest']['state']={'substituted':True};db.execute('UPDATE records SET record=?',(json.dumps(r),))
  with self.assertRaises(PermissionError):self.a.read('PRIVATE-LEDGER')
 def test_public_reset_detected_by_independent_witness(self):
  self.a.execute('one')
  with closing(sqlite3.connect(self.public_path)) as db,db:db.execute('UPDATE head SET revision=NULL,head=NULL')
  with self.assertRaises(PermissionError):self.a.read('PRIVATE-LEDGER')
 def test_changed_operation_payload_rejected(self):
  self.a.execute('one');j=copy.deepcopy(self.job);j['state']['changed']=True
  with self.assertRaises(PermissionError):self.make(jobs={'one':j}).execute('one')
 def test_stale_expected_head_rejected_before_private_effect(self):
  self.a.execute('one');j=copy.deepcopy(self.job);j['salt']='22'*32
  with self.assertRaises(PermissionError):self.make(jobs={'two':j}).execute('two')
  self.assertEqual(self.private_calls,1)
 def test_next_checkpoint_and_old_replay_preserve_history(self):
  one=self.a.execute('one');j=dict(expected=self.public('a'*64),state={'next':'PRIVATE'},salt='22'*32)
  a=self.make(jobs={'one':self.job,'two':j});self.assertEqual(a.execute('two')['version'],2)
  self.assertEqual(a.execute('one'),one);self.assertEqual(a.read('PRIVATE-LEDGER')['version'],2)
  self.assertEqual((self.private_calls,self.cas_calls),(2,2))
 def test_cross_host_competing_writer_one_public_advancement(self):
  a=self.make(self.gateway('other-gateway.db'));other=copy.deepcopy(self.job);other['salt']='22'*32
  b=self.make(self.gateway('third-gateway.db'),jobs={'two':other})
  def run(pair):
   try:return pair[0].execute(pair[1])
   except Exception:return None
  with ThreadPoolExecutor(max_workers=2) as pool:r=list(pool.map(run,[(a,'one'),(b,'two')]))
  self.assertEqual(sum(x is not None for x in r),1);self.assertEqual(self.public('a'*64)['head']['sequence'],1)
 def test_stale_custody_rejected(self):
  self.g.assign(self.a.target,'other','other',2)
  with self.assertRaises(PermissionError):self.a.execute('one')
  self.assertEqual(self.private_calls,0)
 def test_missing_authenticated_reader_denied(self):
  with self.assertRaises(PermissionError):RuntimeCheckpointAuthority(gateway=self.g,principal=lambda:('NX-CODEX','synthetic-writer'),binding=self.binding,public_read=lambda *a:None,public_cas=self.cas,witness=None,private=self.a.private,jobs={'one':self.job})
 def test_same_writer_as_reader_denied(self):
  self.a.public_read.principal='synthetic-writer'
  with self.assertRaises(PermissionError):RuntimeCheckpointAuthority(gateway=self.g,principal=lambda:('NX-CODEX','synthetic-writer'),binding=self.binding,public_read=self.a.public_read,public_cas=self.cas,witness=self.a.witness,private=self.a.private,jobs={'one':self.job})
 def test_il_port_requires_exact_authorized_job(self):
  self.assertEqual(self.a.compare_exchange('PRIVATE-LEDGER',0,self.job['state'])['version'],1)
  with self.assertRaises(PermissionError):self.a.compare_exchange('PRIVATE-LEDGER',1,{'unauthorized':True})
 def test_private_namespace_change_is_not_accepted(self):
  self.a.execute('one');self.a.private.binding['namespace']='wrong'
  with self.assertRaises(PermissionError):self.a.read('PRIVATE-LEDGER')

 def process_recovery(self,stage,code):
  script="""import sys,os,json
from pathlib import Path
from test_runtime_checkpoint import RuntimeTests
from nexus_sandbox.mutation_gateway.gateway import Gateway,RouteRegistry
x=RuntimeTests();x.setUp();x.root=Path(sys.argv[1]);x.public_path=x.root/'public.db';x.private_path=x.root/'private.db'
x.g=Gateway(x.root/'gateway.db',RouteRegistry({'orchestrator.create':'runtime-checkpoint'}));x.a=x.make()
if sys.argv[2]=='private':
 original=x.a.private.create
 def create(*a):original(*a);os._exit(81)
 x.a.private.create=create
elif sys.argv[2]=='public':
 original=x.a.public_cas
 def cas(*a):original(*a);os._exit(82)
 x.a.public_cas=cas
print(json.dumps(x.a.execute('one')))
"""
  env=dict(os.environ,PYTHONPATH=os.pathsep.join(sys.path))
  first=subprocess.run([sys.executable,'-c',script,str(self.root),stage],env=env,capture_output=True,text=True)
  self.assertEqual(first.returncode,code,first.stderr)
  second=subprocess.run([sys.executable,'-c',script,str(self.root),'resume'],env=env,capture_output=True,text=True)
  self.assertEqual(second.returncode,0,second.stderr);self.assertEqual(json.loads(second.stdout)['version'],1)
  with closing(sqlite3.connect(self.private_path)) as db:
   self.assertEqual(db.execute('SELECT count(*) FROM records').fetchone(),(1,));self.assertEqual(db.execute("SELECT n FROM calls WHERE kind='create'").fetchone(),(1,))
  with closing(sqlite3.connect(self.public_path)) as db:self.assertEqual(db.execute("SELECT n FROM calls WHERE kind='cas'").fetchone(),(1,))
 def test_process_death_after_private_commit(self):self.process_recovery('private',81)
 def test_process_death_after_public_commit(self):self.process_recovery('public',82)
 def test_reader_identity_change_on_existing_adapter_denied(self):
  self.a.execute('one');self.a.witness.principal='synthetic-writer'
  with self.assertRaises(PermissionError):self.a.read('PRIVATE-LEDGER')
 def test_custody_change_during_private_read_denied(self):
  self.a.execute('one');original=self.a.private.reader
  def read(*args):
   result=original(*args);self.g.assign(self.a.target,'other','other',2);return result
  self.a.private.reader=reader(read,'runtime_private_record')
  with self.assertRaises(PermissionError):self.a.read('PRIVATE-LEDGER')
 def test_boolean_version_cannot_match_integer(self):
  with self.assertRaises(PermissionError):self.a.compare_exchange('PRIVATE-LEDGER',False,self.job['state'])
 def test_legacy_recovery_ledger_not_repurposed(self):
  from nexus_sandbox.public_checkpoint import validate_public_transition
  from nexus_sandbox.checkpoint_ledger import validate_transition
  root=Path(__file__).resolve().parents[2];raw=(root/'tools/recovery_ledger.json').read_bytes()
  import hashlib
  self.assertEqual(hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest(),'553f02cfa8cc57387293eac38e3ec460adaaa362')
  legacy=json.loads(raw);self.assertEqual(validate_public_transition(legacy,copy.deepcopy(legacy)),legacy['latest'])
  empty=dict(schema_version=1,records=[],latest=None);self.assertIsNone(validate_transition(empty,copy.deepcopy(empty)))

 def test_gray_matter_profile_requires_atlas_and_retained_create_capability(self):
  from nexus_sandbox.mutation_gateway.native_bindings import GRAY
  p=GrayMatterPrivateCheckpoint(namespace='disposable',
   catalog=reader(lambda b:dict(binding=b,capabilities=['checkpoint_save','checkpoint_resume']),'runtime_private_catalog'),
   privacy=reader(lambda b:dict(binding=b,approved=False,isolated=False,public_policy='commitments_only',evidence_ref='not-approved'),'runtime_private_privacy'),
   read=reader(lambda key:None,'runtime_private_record'),create=lambda *a:self.fail('Gray Matter activation attempted'))
  self.assertEqual(p.binding['engine_sha256'],GRAY)
  with self.assertRaises(PermissionError):p.check()
 def test_provider_error_text_is_not_exposed(self):
  def failed(key):raise OSError('PRIVATE-CREDENTIAL-LIKE-DATA')
  self.a.private.reader=reader(failed,'runtime_private_record')
  with self.assertRaises(PermissionError) as error:self.a.execute('one')
  self.assertNotIn('PRIVATE-CREDENTIAL',str(error.exception))

 def test_private_rollback_after_second_checkpoint_holds(self):
  self.a.execute('one');old=self.public('a'*64);j=dict(expected=old,state={'new':'PRIVATE'},salt='22'*32)
  a=self.make(jobs={'two':j});a.execute('two');key=self.public('a'*64)['head']['commitment']
  with closing(sqlite3.connect(self.private_path)) as db,db:db.execute('DELETE FROM records WHERE key=?',(key,))
  with self.assertRaises(PermissionError):a.read('PRIVATE-LEDGER')
 def test_public_rollback_to_old_valid_head_is_not_current(self):
  self.a.execute('one');old=self.public('a'*64);j=dict(expected=old,state={'new':'PRIVATE'},salt='22'*32)
  a=self.make(jobs={'two':j});a.execute('two')
  with closing(sqlite3.connect(self.public_path)) as db,db:db.execute('UPDATE head SET revision=?,head=?',(old['revision'],json.dumps(old['head'])))
  with self.assertRaises(PermissionError):a.read('PRIVATE-LEDGER')
 def test_new_operation_cannot_reuse_retained_salt(self):
  self.job['salt']='ab'*32;self.a=self.make();self.a.execute('one')
  for salt in (self.job['salt'],self.job['salt'].upper(),'ab '*32):
   j=dict(expected=self.public('a'*64),state={'new':'PRIVATE'},salt=salt)
   with self.assertRaises(PermissionError):self.make(jobs={'two':j}).execute('two')
  self.assertEqual(self.private_calls,1)
 def test_existing_il_authority_read_cas_contract(self):
  from nexus_sandbox.incremental_learning.checkpoint import CheckpointAuthority
  self.a.execute('one');j=dict(expected=self.public('a'*64),state={'next':'PRIVATE'},salt='22'*32)
  a=self.make(jobs={'two':j});authority=CheckpointAuthority(reader(a.read,'learning_checkpoint_authority'),a.compare_exchange)
  old=authority.read('PRIVATE-LEDGER');new=authority.cas('PRIVATE-LEDGER',old,j['state'])
  self.assertEqual(new,dict(version=2,state=j['state']));self.assertEqual(self.cas_calls,2)

 def test_changed_atlas_assessment_cannot_rebind_retained_manifest(self):
  self.a.execute('one');self.a.private.assessment['revision']='changed'
  with self.assertRaises(PermissionError):self.a.read('PRIVATE-LEDGER')

 def test_exact_retry_during_inflight_cas_does_not_dispatch_twice(self):
  from threading import Event
  entered=Event();release=Event();original=self.a.public_cas
  def delayed(*args):
   entered.set();assert release.wait(3);return original(*args)
  self.a.public_cas=delayed
  with ThreadPoolExecutor(max_workers=1) as pool:
   running=pool.submit(self.a.execute,'one')
   try:
    self.assertTrue(entered.wait(3))
    with self.assertRaises(PermissionError):self.make().execute('one')
   finally:release.set()
   complete=running.result()
  self.assertEqual(self.make().execute('one'),complete);self.assertEqual((self.private_calls,self.cas_calls),(1,1))
 def test_exact_concurrent_completion_reuses_retained_receipt(self):
  original=self.g.reconcile;done=[]
  def race(**kw):
   if not done:
    done.append(True);self.a.execute('one')
   return original(**kw)
  self.g.reconcile=race
  self.assertEqual(self.a.execute('one')['version'],1);self.assertEqual((self.private_calls,self.cas_calls),(1,1))
 def test_corrupt_gateway_receipt_does_not_reopen_dispatch(self):
  self.a.execute('one')
  with closing(sqlite3.connect(self.g.path)) as db,db:db.execute("UPDATE evidence SET receipt='{}'")
  with self.assertRaises(PermissionError):self.make().execute('one')
  self.assertEqual((self.private_calls,self.cas_calls),(1,1))
