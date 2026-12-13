"""Host-owned IL selector. Preserves the upstream Gateway/SecureHost unchanged."""
import json
from ..mutation_gateway.gateway import digest,transaction
from .checkpoint import CheckpointGuard,CheckpointHeld
from .receipt_lifecycle import transition

class LearningAdapter:
    def __init__(self,*,secure_host,guard,key,jobs):
        if type(guard) is not CheckpointGuard or not key:raise CheckpointHeld('Existing host checkpoint/key required')
        if secure_host.g.path!=guard.gateway.path:raise CheckpointHeld('Gateway journal mismatch')
        self.host,self.guard,self.key=secure_host,guard,key
        self.jobs=json.loads(json.dumps(jobs))
        for op,job in self.jobs.items():
            if set(job)!={'alias','receipt','mac'} or job['receipt'].get('event')!=op:
                raise CheckpointHeld('Exact host lifecycle job required')
    def payload(self,op):
        j=self.jobs[op];return dict(receipt=j['receipt'],mac=j['mac'])
    def provider(self,resource,route,payload):
        # This port belongs inside the trusted host; callers receive execute only.
        op=payload.get('receipt',{}).get('event')
        if op not in self.jobs or payload!=self.payload(op) or resource.key()!=self.guard.binding['target'] or route!='learning.transition':
            raise CheckpointHeld('Unregistered lifecycle mutation')
        transition(self.guard.path,payload['receipt'],payload['mac'],self.key,self.jobs[op]['receipt'],
                   checkpoint=self.guard.bind(op,payload,route))
    def execute(self,op):
        if type(op) is not str or op not in self.jobs:raise CheckpointHeld('Registered operation selector required')
        b=self.guard.binding;payload=self.payload(op);bound=self.guard.bind(op,payload)
        if self.host.principal()!=(b['worker'],b['principal']):raise CheckpointHeld('Executing host principal changed')
        if self.host.resolve(self.jobs[op]['alias']).key()!=b['target']:raise CheckpointHeld('Exact destination changed')
        # Reconciliation may finish a committed pending checkpoint, never reapply.
        value=self.guard.recover();s=value['state']
        row=next((c for c in s['completed'] if c['op']==op),None)
        if row is None:
            if self.guard.gateway.state(op) is not None:raise CheckpointHeld('Uncertain operation; no checkpointed committed effect')
            self.host.dispatch(op=op,target=self.jobs[op]['alias'],epoch=b['epoch'],route='learning.transition',payload=payload)
            value=self.guard.validate(unsettled=True);row=next(c for c in value['state']['completed'] if c['op']==op)
        if row['payload_sha256']!=digest(payload) or row['gateway_binding']!=bound.gateway_binding:
            raise CheckpointHeld('Conflicting retained operation')
        def observe(o,t):return self.guard.observe(bound,self.guard.head())
        if self.guard.gateway.state(op)==('UNCERTAIN',):
            self.guard.gateway.reconcile(op=op,target=b['target'],worker=b['worker'],account=b['principal'],epoch=b['epoch'],
                route='learning.transition',expected_digest=digest(payload),observe=observe)
        evidence=observe(op,b['target'])
        with transaction(self.guard.gateway.path) as db:
            saved=db.execute('SELECT receipt FROM evidence WHERE op=?',(op,)).fetchone()
        # Gateway evidence records the head when reconciled. A subsequent suspend
        # may change the current head, so compare stable operation attribution.
        if self.guard.gateway.state(op)!=('VERIFIED',) or saved is None:raise CheckpointHeld('Gateway completion unavailable')
        retained=json.loads(saved[0])
        for k in ('operation','target','digest','provider_ref','terminal','attributed','ledger_id'):
            if retained.get(k)!=evidence.get(k):raise CheckpointHeld('Gateway independent readback mismatch')
        self.guard.validate()
        return dict(status='VERIFIED_ADVISORY_TRANSITION',operation=op,receipt=retained,
                    publication='HELD_EXISTING_GATES',provider_mutation_replayed=False)
