"""Worker wire boundary: operation IDs only, no caller-supplied host authority.

Provision inside a trusted host. Expose handle(bytes) over the existing isolated
worker transport, NEVER the Python object or provisioning factory to worker code.
This module installs no server/credentials or OS sandbox and proves no CP02/CP09.
"""
import json
from dataclasses import asdict
from .cortex_bridge import GuardedRequest, Permit
from .dispatcher import dispatch_native
from .native_bindings import freeze, plan_native, validate_payload
from .secure_host import Resource, SecureHost
from .gateway import digest, transaction


def _assessment_jobs(jobs):
    result={}
    for op,job in jobs.items():
        temporal=job.get('temporal')
        plain={k:v for k,v in job.items() if k!='temporal'}
        result[op]=freeze(plain)
        if temporal is not None:
            from ..offline_timeline import DateEvidence
            if type(temporal) is not dict or set(temporal)!={'left','right','relation','supporting_sources'}:
                raise PermissionError('Exact Timeline preparation contract')
            encoded=dict(relation=temporal['relation'],supporting_sources=temporal['supporting_sources'])
            for side in ('left','right'):
                event,start,end=temporal[side]
                if type(event) is not DateEvidence:
                    raise PermissionError('Pinned Timeline date evidence required')
                encoded[side]=[asdict(event),start,end]
            frozen=freeze(encoded)
            for side in ('left','right'):
                event,start,end=frozen[side]
                frozen[side]=(DateEvidence(**event),start,end)
            result[op]['temporal']=frozen
    return result


def provision_runtime(*, gateway, resources, principal, cortex_read, cortex_send,
                      native_send, grants, supervised_jobs=None, assessments=None):
    """TRUSTED provisioning only; all callbacks/authority remain host-owned.

    grants/native payloads and supervised_jobs must already have owner authority.
    Runtime construction does not grant or transfer custody. Existing intents are
    not overwritten; existing UNCERTAIN state must be reconciled separately.
    """
    resources = dict(resources)
    if any(type(v) is not Resource for v in resources.values()):
        raise PermissionError('Host resource registry required')
    for p in (principal,cortex_read,cortex_send,native_send):
        if not callable(p):
            raise PermissionError('Trusted host port required')
    jobs = freeze(supervised_jobs or {})
    assessment_jobs = _assessment_jobs(assessments or {})
    granted = freeze(grants)
    if set(jobs) & set(granted) or (set(jobs)|set(granted)) & set(assessment_jobs):
        raise PermissionError('Operation IDs must be unique across all kinds')
    for key, job in jobs.items():
        if set(job) != {'target','epoch','arguments','payload'} or 'request' in job['arguments']:
            raise PermissionError('Host supervised job contract')
        original_gate = supervised_jobs[key]['arguments'].get('analysis_gate')
        if (type(original_gate) is not dict
                or type(original_gate.get('required_domains')) is not tuple):
            raise PermissionError('Existing exact analysis gate required')
        job['arguments']['analysis_gate']['required_domains'] = tuple(original_gate['required_domains'])
        if key in granted:
            raise PermissionError('Conflicting job')
    def resolve(alias):
        if type(alias) is not str or alias not in resources:
            raise PermissionError('Unregistered resource')
        return resources[alias]

    def send(resource, route, payload):
        worker, account = principal()
        # Require an original gateway reservation before exposing ANY mutation port.
        with transaction(gateway.path) as db:
            row = db.execute("SELECT id,binding FROM ops WHERE target=? AND state='UNCERTAIN'",
                             (resource.key(),)).fetchone()
            custody = db.execute('SELECT worker,account,epoch FROM custody WHERE target=?',
                                 (resource.key(),)).fetchone()
        if row is None or custody is None or custody[:2] != (worker,account):
            raise PermissionError('No active gateway reservation')
        expected = digest([resource.key(),worker,account,custody[2],route,digest(payload)])
        if row[1] != expected:
            raise PermissionError('Reserved effect binding mismatch')
        if row[0] in granted:
            grant = granted[row[0]]
            if payload != grant['payload'] or route != plan_native(grant['operation'],payload)['route']:
                raise PermissionError('Native grant mismatch')
            return native_send(resource, plan_native(grant['operation'],payload))
        if row[0] in jobs and route == 'host.create' and payload == jobs[row[0]]['payload']:
            return cortex_send(resource, payload)
        raise PermissionError('Unregistered mutation path')

    host = SecureHost(gateway, resolve, principal, send)
    def retain_authorization(op, resource, worker, account, epoch, route, payload):
        expected=digest([resource.key(),worker,account,epoch,route,digest(payload)])
        with transaction(gateway.path) as db:
            existing=db.execute('SELECT binding FROM host_intents WHERE op=?',(op,)).fetchone()
        if existing is not None:
            if existing != (expected,):
                raise PermissionError('Retained authorization conflicts; no overwrite')
            return  # Fresh-process reattachment never resets uncertain dispatch state.
        host.authorize(op,resource,worker,account,epoch,route,payload)
    for op, grant in granted.items():
        if set(grant) != {'operation','target','epoch','payload'}:
            raise PermissionError('Exact host native grant required')
        grant['payload'] = validate_payload(grant['operation'],grant['payload'])
        plan = plan_native(grant['operation'],grant['payload'])
        worker,account = principal()
        retain_authorization(op,resolve(grant['target']),worker,account,grant['epoch'],plan['route'],grant['payload'])
    for op, job in jobs.items():
        worker,account = principal()
        retain_authorization(op,resolve(job['target']),worker,account,job['epoch'],'host.create',job['payload'])

    def pairs(items):
        value = {}
        for k,v in items:
            if k in value:
                raise PermissionError('Duplicate request key')
            value[k]=v
        return value

    def handle(raw):
        if type(raw) is not bytes or len(raw)>65536:
            raise PermissionError('Bounded serialized request required')
        try:
            request=json.loads(raw.decode('utf-8'),object_pairs_hook=pairs,
                               parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
        except (ValueError,UnicodeError) as e:
            raise PermissionError('Invalid worker request') from None
        if type(request) is not dict or set(request) != {'kind','operation_id'}:
            raise PermissionError('Worker cannot supply callbacks, ports, bindings or arguments')
        kind,op=request['kind'],request['operation_id']
        if type(kind) is not str or type(op) is not str:
            raise PermissionError('Invalid operation selector')
        if kind=='native' and op in granted:
            grant=granted[op]
            result=dispatch_native(secure_host=host,op=op,**grant)
        elif kind=='supervised' and op in jobs:
            from ..transcript_supervised_host import execute_supervised
            job=jobs[op]
            permit=Permit(op,job['target'],job['epoch'],'host.create',digest(job['payload']))
            result=execute_supervised(request=GuardedRequest(host,cortex_read,permit),**job['arguments'])
        elif kind=='assessment' and op in assessment_jobs:
            # Optional PR397 dependency; missing adapter fails closed, never publishes.
            from ..combined_knowledge import prepare_tiered
            result=prepare_tiered(**assessment_jobs[op])
        else:
            raise PermissionError('Operation not provisioned for this configuration')
        return json.dumps(result,sort_keys=True,allow_nan=False).encode('utf-8')
    return handle
