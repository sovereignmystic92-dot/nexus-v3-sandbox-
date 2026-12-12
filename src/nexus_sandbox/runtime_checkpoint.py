"""Private runtime checkpoint protocol over existing Gateway/reader contracts.

No server, credentials, provider SDK, scheduler or recovery-ledger migration.
Host-owned ports only. Gray Matter activation requires Atlas privacy/isolation
and advertised retained-create/exact-read capability; none is installed here.
"""
import hashlib
import json
import re
from .checkpoint_ledger import canonical, manifest_hash, require
from .mutation_gateway.gateway import Gateway, digest, transaction
from .evidence_reader import require_reader

def authenticated_read(port,*args):
    try:return port(*args)
    except Exception:raise RuntimeHeld('Authenticated runtime reader unavailable') from None


SCHEMA = 'nexus.runtime-checkpoint.v1'
DOMAIN = b'nexus.runtime-checkpoint.salted.v1\x00'


class RuntimeHeld(PermissionError):
    pass


def frozen(value):
    return json.loads(canonical(value))


def commitment(manifest, salt):
    require(type(salt) is bytes and len(salt)==32, 'Retained private 256-bit salt required')
    return hashlib.sha256(DOMAIN + salt + canonical(manifest)).hexdigest()


def validate_head(head, stream):
    if head is None:
        return
    require(type(head) is dict and set(head)=={'schema','stream','sequence','commitment','previous'}, 'Sanitized runtime head required')
    require(head['schema']==SCHEMA and head['stream']==stream, 'Runtime scope mismatch')
    require(type(head['sequence']) is int and 1<=head['sequence']<=10000, 'Runtime sequence invalid')
    for key in ('commitment','previous'):
        if key=='previous' and head['sequence']==1:
            require(head[key] is None,'Runtime genesis predecessor invalid')
        else:
            require(type(head[key]) is str and re.fullmatch('[0-9a-f]{64}',head[key]) is not None,'Runtime digest invalid')


class PrivateCheckpointProvider:
    """Optional private host-port adapter, not an advertised native API claim.

    create(key, record) must retain once under the exact commitment key.
    read(key) must independently authenticate exact record/operation attribution.
    Actual native mapping, privacy, key custody and isolation need Atlas evidence.
    """
    def __init__(self, *, service, engine_sha256, namespace, catalog, privacy, read, create, assessment=None):
        require_reader(catalog,'runtime_private_catalog')
        require_reader(privacy,'runtime_private_privacy')
        require_reader(read,'runtime_private_record')
        if (any(type(v) is not str or not v.strip() for v in (service,namespace))
                or not re.fullmatch('[0-9a-f]{64}',engine_sha256) or not callable(create)):
            raise RuntimeHeld('Pinned private provider binding required')
        self.binding=dict(service=service,engine_sha256=engine_sha256,namespace=namespace)
        self.assessment=frozen(assessment)
        self.catalog,self.privacy,self.reader,self.create=catalog,privacy,read,create
        self.identities=[r.identity() for r in (catalog,privacy,read)]

    def check(self):
        a=self.assessment
        if (type(a) is not dict or set(a)!={'id','revision','sha256','assessor'}
                or any(type(a[k]) is not str or not a[k].strip() for k in a)
                or re.fullmatch('[0-9a-f]{64}',a['sha256']) is None):
            raise RuntimeHeld('Pinned Atlas privacy/isolation assessment required')
        current=[require_reader(r,c) for r,c in ((self.catalog,'runtime_private_catalog'),(self.privacy,'runtime_private_privacy'),(self.reader,'runtime_private_record'))]
        if current!=self.identities:raise RuntimeHeld('Private reader identity changed')
        binding=frozen(self.binding)
        catalog=authenticated_read(self.catalog,binding);privacy=authenticated_read(self.privacy,binding)
        if (type(catalog) is not dict or catalog.get('binding')!=binding
                or type(catalog.get('capabilities')) is not list
                or any(type(x) is not str for x in catalog['capabilities'])
                or not {'retained_create_once','exact_record_read','operation_attribution'}<=set(catalog['capabilities'])):
            raise RuntimeHeld('Private provider capability unavailable')
        if (type(privacy) is not dict or privacy.get('binding')!=binding
                or privacy.get('assessment')!=a or privacy.get('approved') is not True or privacy.get('isolated') is not True
                or privacy.get('public_policy')!='commitments_only'
                or type(privacy.get('evidence_ref')) is not str or not privacy['evidence_ref']):
            raise RuntimeHeld('Private provider privacy/isolation assessment required')

    def read(self,key):
        self.check()
        result=authenticated_read(self.reader,key)
        if (type(result) is not dict or result.get('binding')!=self.binding or result.get('key')!=key
                or result.get('terminal') is not True or result.get('attributed') is not True
                or type(result.get('provider_ref')) is not str or not result['provider_ref']):
            raise RuntimeHeld('Independent private identity/readback mismatch')
        return result


class GrayMatterPrivateCheckpoint(PrivateCheckpointProvider):
    def __init__(self, **ports):
        from .mutation_gateway.native_bindings import GRAY
        super().__init__(service='gray-matter',engine_sha256=GRAY,**ports)


class RuntimeCheckpointAuthority:
    """Trusted active-host runtime adapter, exposing execute(registered_op) only.

    Public CAS must be atomic at the existing service. Witness is an independently
    authenticated current minimum/reference, outside local rollback custody.
    Labels/callables do not prove these semantics or administrative independence.
    All sensitive state, salts, jobs and phase intents stay in the private journal.
    """
    def __init__(self, *, gateway, principal, binding, public_read, public_cas,
                 witness, private, jobs):
        require_reader(public_read,'runtime_public_head')
        require_reader(witness,'runtime_checkpoint_witness')
        if (type(gateway) is not Gateway or type(private) not in (PrivateCheckpointProvider,GrayMatterPrivateCheckpoint)
                or not callable(principal) or not callable(public_cas)
                or type(binding) is not dict or set(binding)!={'stream','ledger_id','worker','principal','epoch'}
                or not re.fullmatch('[0-9a-f]{64}',binding['stream'])
                or type(binding['epoch']) is not int or binding['epoch']<1
                or any(type(binding[k]) is not str or not binding[k] for k in ('ledger_id','worker','principal'))):
            raise RuntimeHeld('Existing scoped host runtime binding required')
        if any(r.principal==binding['principal'] for r in (public_read,witness,private.reader,private.privacy)):
            raise RuntimeHeld('Independent authenticated readers required')
        self.g,self.principal=gateway,principal
        self.binding=frozen(binding);self.target='runtime-checkpoint:'+binding['stream']
        self.public_read,self.public_cas,self.witness=public_read,public_cas,witness
        self.reader_identities=[r.identity() for r in (public_read,witness)]
        self.private,self.jobs=private,frozen(jobs)
        with transaction(self.g.path) as db:
            db.execute('CREATE TABLE IF NOT EXISTS runtime_checkpoint_intents '
                       '(op TEXT PRIMARY KEY,payload TEXT NOT NULL,phase TEXT NOT NULL,salt TEXT UNIQUE NOT NULL)')

    def _custody(self,db):
        b=self.binding
        if (self.principal()!=(b['worker'],b['principal'])
                or db.execute('SELECT worker,account,epoch FROM custody WHERE target=?',(self.target,)).fetchone()!=(b['worker'],b['principal'],b['epoch'])):
            raise RuntimeHeld('Runtime caller/custody changed')

    def _public(self):
        identities=[require_reader(self.public_read,'runtime_public_head'),require_reader(self.witness,'runtime_checkpoint_witness')]
        if identities!=self.reader_identities:raise RuntimeHeld('Public reader identity changed')
        if any(r.principal==self.binding['principal'] for r in (self.public_read,self.witness,self.private.reader,self.private.privacy)):
            raise RuntimeHeld('Independent reader identity changed')
        observation=authenticated_read(self.public_read,self.binding['stream']);witness=authenticated_read(self.witness,self.binding['stream'])
        if (type(observation) is not dict or set(observation)!={'revision','head'}
                or type(witness) is not dict or set(witness)!={'stream','sequence','head_sha256'}
                or type(witness['sequence']) is not int):
            raise RuntimeHeld('Authenticated current public reference unavailable')
        head=observation['head'];validate_head(head,self.binding['stream'])
        if (head is None and observation['revision'] is not None
                or head is not None and (type(observation['revision']) is not str or not observation['revision'])):
            raise RuntimeHeld('Public version identity invalid')
        expected=dict(stream=self.binding['stream'],sequence=0 if head is None else head['sequence'],
                      head_sha256=None if head is None else manifest_hash(head))
        if witness!=expected:raise RuntimeHeld('Public rollback/reset or stale witness')
        with transaction(self.g.path) as db:self._custody(db)
        return observation

    def _record(self,head):
        result=self.private.read(head['commitment']);record=result.get('record')
        if type(record) is not dict or set(record)!={'manifest','salt','commitment'}:
            raise RuntimeHeld('Private manifest shape mismatch')
        m=record['manifest']
        if (type(m) is not dict or set(m)!={'schema','binding','provider','assessment','operation','sequence','previous','state'}
                or m['schema']!=SCHEMA or m['binding']!=self.binding or m['provider']!=self.private.binding
                or m['assessment']!=self.private.assessment
                or type(m['sequence']) is not int or m['sequence']!=head['sequence']
                or type(m['operation']) is not str or not m['operation'] or result.get('operation')!=m['operation']
                or record['commitment']!=head['commitment'] or type(m['state']) is not dict):
            raise RuntimeHeld('Private provider/manifest substitution')
        validate_head(m['previous'],self.binding['stream'])
        if ((None if m['previous'] is None else manifest_hash(m['previous']))!=head['previous']
                or (0 if m['previous'] is None else m['previous']['sequence'])!=head['sequence']-1):
            raise RuntimeHeld('Private predecessor/sequence changed')
        if type(record['salt']) is not str or re.fullmatch('[0-9a-f]{64}',record['salt']) is None:
            raise RuntimeHeld('Canonical retained private salt required')
        try:salt=bytes.fromhex(record['salt'])
        except (TypeError,ValueError):raise RuntimeHeld('Private salt unavailable') from None
        if commitment(m,salt)!=head['commitment']:raise RuntimeHeld('Private commitment mismatch')
        return record

    def read(self,ledger_id):
        if ledger_id!=self.binding['ledger_id']:raise RuntimeHeld('Wrong private ledger')
        observed=self._public();head=observed['head']
        if head is None:raise RuntimeHeld('Runtime reference uninitialized')
        record=self._record(head)
        # Recheck both the independently authenticated frontier and custody after
        # private I/O. No cached/local head substitutes for current external state.
        if self._public()!=observed:raise RuntimeHeld('Runtime head changed during readback')
        return dict(version=head['sequence'],state=frozen(record['manifest']['state']))

    def _phase(self,op,phase,expected=None):
        with transaction(self.g.path) as db:
            db.execute('BEGIN IMMEDIATE');self._custody(db)
            if expected is None:
                return db.execute('UPDATE runtime_checkpoint_intents SET phase=? WHERE op=?',(phase,op)).rowcount==1
            return db.execute('UPDATE runtime_checkpoint_intents SET phase=? WHERE op=? AND phase=?',(phase,op,expected)).rowcount==1

    def _accepted(self,candidate):
        observation=self._public();head=observation['head']
        while head is not None and head['sequence']>candidate['sequence']:
            head=self._record(head)['manifest']['previous']
        if head!=candidate:raise RuntimeHeld('Original public advancement not observed; reconcile only')
        self._record(candidate)
        if self._public()!=observation:raise RuntimeHeld('Current reference changed during verification')

    def execute(self,op):
        if type(op) is not str or op not in self.jobs:raise RuntimeHeld('Host registered runtime operation required')
        self.private.check()
        if self.private.assessment['assessor']==self.binding['principal']:
            raise RuntimeHeld('Independent Atlas assessment required')
        job=frozen(self.jobs[op])
        if set(job)!={'expected','state','salt'} or type(job['state']) is not dict:
            raise RuntimeHeld('Exact scoped runtime job required')
        expected=job['expected']
        if type(expected) is not dict or set(expected)!={'revision','head'}:raise RuntimeHeld('Exact expected public observation required')
        validate_head(expected['head'],self.binding['stream'])
        m=dict(schema=SCHEMA,binding=self.binding,provider=self.private.binding,assessment=self.private.assessment,operation=op,
               sequence=1 if expected['head'] is None else expected['head']['sequence']+1,
               previous=expected['head'],state=job['state'])
        if type(job['salt']) is not str or re.fullmatch('[0-9a-f]{64}',job['salt']) is None:
            raise RuntimeHeld('Canonical retained private salt required')
        try:c=commitment(m,bytes.fromhex(job['salt']))
        except (TypeError,ValueError):raise RuntimeHeld('Retained private salt required') from None
        record=dict(manifest=m,salt=job['salt'],commitment=c)
        head=dict(schema=SCHEMA,stream=self.binding['stream'],sequence=m['sequence'],commitment=c,
                  previous=None if expected['head'] is None else manifest_hash(expected['head']))
        payload=dict(expected=expected,record=record,head=head)
        raw=canonical(payload).decode();new=False
        observed=self._public()  # External I/O stays outside the journal transaction.
        with transaction(self.g.path) as db:
            db.execute('BEGIN IMMEDIATE');self._custody(db)
            old=db.execute('SELECT payload,phase FROM runtime_checkpoint_intents WHERE op=?',(op,)).fetchone()
            if old is not None:
                if old[0]!=raw:raise RuntimeHeld('Conflicting runtime replay')
            else:
                if db.execute('SELECT 1 FROM runtime_checkpoint_intents WHERE salt=?',(job['salt'],)).fetchone():
                    raise RuntimeHeld('Private salt reuse prohibited')
                if observed!=expected:raise RuntimeHeld('Stale runtime checkpoint')
                db.execute('INSERT INTO runtime_checkpoint_intents VALUES(?,?,?,?)',(op,raw,'PREPARED',job['salt']));new=True
        b=self.binding
        def send(_):
            if not self._phase(op,'PRIVATE_INTENT','PREPARED'):
                raise RuntimeHeld('Private dispatch already reserved')
            self.private.check()
            self.private.create(c,record)  # At most once; later runs read exact key.
            return self._continue(op,payload)
        state=self.g.state(op)
        if state is None:
            if not new:raise RuntimeHeld('Interrupted before gateway reservation; review required')
            try:self.g.dispatch(op=op,target=self.target,worker=b['worker'],account=b['principal'],epoch=b['epoch'],
                route='orchestrator.create',payload=payload,expected_digest=digest(payload),provider=send)
            except Exception:pass  # Original intent determines read-only/phase recovery.
        elif state not in (('UNCERTAIN',),('VERIFIED',)):
            raise RuntimeHeld('Original runtime reservation unavailable')
        if self.g.state(op)==('UNCERTAIN',):
            self._continue(op,payload)
            try:self.g.reconcile(op=op,target=self.target,worker=b['worker'],account=b['principal'],epoch=b['epoch'],
                route='orchestrator.create',expected_digest=digest(payload),observe=lambda *a:self._evidence(op,payload))
            except PermissionError:
                if self.g.state(op)!=('VERIFIED',):raise
        if self.g.state(op)!=('VERIFIED',):raise RuntimeHeld('Runtime effect remains uncertain')
        evidence=self._evidence(op,payload)
        with transaction(self.g.path) as db:
            self._custody(db)
            reserved=db.execute('SELECT target,binding,state FROM ops WHERE id=?',(op,)).fetchone()
            saved=db.execute('SELECT receipt FROM evidence WHERE op=?',(op,)).fetchone()
        binding=digest([self.target,b['worker'],b['principal'],b['epoch'],'orchestrator.create',digest(payload)])
        if reserved!=(self.target,binding,'VERIFIED') or saved is None or json.loads(saved[0])!=evidence:
            raise RuntimeHeld('Original gateway completion binding unavailable')
        self._phase(op,'VERIFIED')
        return dict(version=m['sequence'],state=frozen(m['state']))

    def _continue(self,op,payload):
        self._record(payload['head'])  # Also resolves lost private acknowledgment.
        with transaction(self.g.path) as db:
            self._custody(db);phase=db.execute('SELECT phase FROM runtime_checkpoint_intents WHERE op=?',(op,)).fetchone()[0]
        if phase=='PRIVATE_INTENT':
            if self._public()!=payload['expected']:
                self._accepted(payload['head']);return
            # Conditional journal reservation permits only one exact concurrent
            # retry to dispatch the CAS. Others reconcile, never resend.
            if self._phase(op,'PUBLIC_INTENT','PRIVATE_INTENT'):
                try:self.public_cas(self.binding['stream'],payload['expected']['revision'],frozen(payload['head']))
                except Exception:pass
        # PUBLIC_INTENT is reconciliation only, even when the old head remains.
        self._accepted(payload['head'])

    def _evidence(self,op,payload):
        self._accepted(payload['head'])
        return dict(operation=op,target=self.target,digest=digest(payload),terminal=True,attributed=True,
                    provider_ref=payload['head']['commitment'])

    def compare_exchange(self,ledger_id,expected_version,state):
        """Optional existing IL authority port; only pre-authorized jobs qualify.

        The host must separately provision its authenticated state-reader service.
        This function creates no signer, reviewer grant or executable backend.
        """
        if ledger_id!=self.binding['ledger_id']:raise RuntimeHeld('Wrong private ledger')
        if type(expected_version) is not int or expected_version<0 or type(state) is not dict:
            raise RuntimeHeld('Exact runtime version/state required')
        matches=[op for op,j in self.jobs.items() if j['state']==state
                 and (0 if j['expected']['head'] is None else j['expected']['head']['sequence'])==expected_version]
        if len(matches)!=1:raise RuntimeHeld('Exact authorized runtime checkpoint job unavailable')
        return self.execute(matches[0])
