"""Worker wire boundary: operation IDs only, no caller-supplied host authority.

Provision inside a trusted host. Expose handle(bytes) over the existing isolated
worker transport, NEVER the Python object or provisioning factory to worker code.
This module installs no server/credentials or OS sandbox and proves no CP02/CP09.
"""
import json
from .cortex_bridge import GuardedRequest, Permit
from .dispatcher import dispatch_native
from .native_bindings import freeze, plan_native, validate_payload
from .secure_host import Resource, SecureHost
from .gateway import digest, transaction


def provision_runtime(*, gateway, resources, principal, cortex_read, cortex_send,
                      native_send, grants, supervised_jobs=None, assessments=None,
                      provenance_adapter=None, provenance_jobs=None, historical_jobs=None,
                      unified_jobs=None, legacy_reader=None, native_readback=None, native_provider=None,
                      restored_reader=None, restored_jobs=None):
    """TRUSTED provisioning only; all callbacks/authority remain host-owned.

    grants/native payloads and supervised_jobs must already have owner authority.
    Runtime construction does not grant or transfer custody. Existing intents are
    not overwritten; existing UNCERTAIN state must be reconciled separately.
    """
    if native_provider is not None:
        from .native_bindings import NativeProviderBinding
        if type(native_provider) is not NativeProviderBinding or native_provider.path!=gateway.path:
            raise PermissionError('Same-journal trusted native provider binding required')
    def disabled(*args):raise PermissionError('Transport disabled in this configuration')
    cortex_read=disabled if cortex_read is None else cortex_read
    cortex_send=disabled if cortex_send is None else cortex_send
    native_send=disabled if native_send is None else native_send
    resources = dict(resources)
    if any(type(v) is not Resource for v in resources.values()):
        raise PermissionError('Host resource registry required')
    for p in (principal,cortex_read,cortex_send,native_send):
        if not callable(p):
            raise PermissionError('Trusted host port required')
    jobs = freeze(supervised_jobs or {})
    if assessments:
        raise PermissionError('Unbound assessment inputs disabled; verified provenance required')
    provenance_jobs=freeze(provenance_jobs or {})
    historical_jobs=freeze(historical_jobs or {})
    if provenance_jobs or historical_jobs:
        from ..provenance_adapter import ProvenanceAdapter
        if type(provenance_adapter) is not ProvenanceAdapter:
            raise PermissionError('Trusted provenance adapter required')
        if provenance_adapter.path!=gateway.path:
            raise PermissionError('Existing host gateway journal required')
    restored_jobs=freeze(restored_jobs or {})
    if restored_jobs:
        from ..knowledge_mastery_exchange import RestoredMasteryReader
        if type(restored_reader) is not RestoredMasteryReader:raise PermissionError('Trusted restored reader required')
    granted = freeze(grants)
    unified_jobs=freeze(unified_jobs or {})
    sets=[set(jobs),set(granted),set(provenance_jobs),set(historical_jobs),set(unified_jobs),set(restored_jobs)]
    if sum(map(len,sets))!=len(set().union(*sets)):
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
            plan=plan_native(grant['operation'],payload)
            if native_provider is not None:
                context=dict(operation=row[0],worker=worker,principal=account,target=resource.key(),
                    epoch=custody[2],route=route,payload_sha256=digest(payload),source_bindings=plan['source_bindings'])
                return native_provider.send(resource,plan,context)
            return native_send(resource,plan)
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

    unified_native={job.get("native_operation") for job in unified_jobs.values()} - {None}
    unified=None
    if unified_jobs:
        from ..unified_nexus import UnifiedNexus
        from ..evidence_reader import require_reader
        from ..provenance_adapter import canonical,checksum
        def native_step(op,snapshot,first):
            # Only existing host native grants; no implicit custody or authority.
            if op not in granted:raise PermissionError('Native operation not authorized')
            active_reader=native_provider.reader if native_provider is not None else native_readback
            require_reader(active_reader,'native_operation_readback')
            grant=granted[op];payload=grant['payload']
            pins=sorted([dict(id=s['source_id'],revision=s['revision'],sha256=s['archive_sha256'])
                         for s in snapshot['sources'].values()],key=lambda s:canonical(s))
            if sorted(payload['source_bindings'],key=lambda s:canonical(s))!=pins:
                raise PermissionError('Cross-component source binding mismatch')
            primary=snapshot['sources'][snapshot['roles']['primary']]
            n=payload['native']
            if grant['operation']=='checkpoint.create':
                if n['state']!=dict(nexus_source_snapshot=snapshot):
                    raise PermissionError('Checkpoint handoff bytes/limitations mismatch')
            elif grant['operation']=='fact.create':
                if (n['text']!=primary['text'] or n['quote']!=primary['text']
                        or n['source']!=canonical(snapshot)):
                    raise PermissionError('Fact handoff bytes/limitations mismatch')
            else:raise PermissionError('Unified ingestion requires exact checkpoint or fact grant')
            resource=resolve(grant['target']);worker,account=principal()
            route=plan_native(grant['operation'],payload)['route']
            binding=digest([resource.key(),worker,account,grant['epoch'],route,digest(payload)])
            with transaction(gateway.path) as db:
                retained=db.execute('SELECT target,binding,state FROM ops WHERE id=?',(op,)).fetchone()
            if retained is None:
                if not first:return dict(state='HELD',reason='INTERRUPTED_BEFORE_GATEWAY_RESERVATION_REVIEW_REQUIRED')
                try:dispatch_native(secure_host=host,op=op,**grant)
                except Exception:pass  # Read original journal; never resend after an uncertain result.
            elif retained[:2]!=(resource.key(),binding):
                raise PermissionError('Retained native operation mismatch')
            def observe(operation,target):return native_provider.observe(operation,target) if native_provider is not None else native_readback(operation,target)
            state=gateway.state(op)
            if state==('UNCERTAIN',):
                try:gateway.reconcile(op=op,target=resource.key(),worker=worker,account=account,
                    epoch=grant['epoch'],route=route,expected_digest=digest(payload),observe=observe)
                except PermissionError:
                    # Another exact retry may have committed the verified receipt.
                    if gateway.state(op)!=('VERIFIED',):raise
            if gateway.state(op)!=('VERIFIED',):return dict(state='HELD',reason='NATIVE_DISPATCH_NOT_VERIFIED')
            # Require independently authenticated fresh destination evidence even
            # when the original gateway has a retained completion receipt.
            evidence=observe(op,resource.key())
            with transaction(gateway.path) as db:
                saved=db.execute('SELECT receipt FROM evidence WHERE op=?',(op,)).fetchone()
                current=db.execute('SELECT worker,account,epoch FROM custody WHERE target=?',(resource.key(),)).fetchone()
            if (saved is None or json.loads(saved[0])!=evidence
                    or current!=(worker,account,grant['epoch'])):
                raise PermissionError('Native receipt/custody readback mismatch')
            return dict(state='COMPLETED',native_operation=op,receipt=evidence,
                        native_reader=active_reader.identity(),source_snapshot_sha256=checksum(snapshot))
        unified=UnifiedNexus(gateway=gateway,jobs=unified_jobs,provenance=provenance_adapter,
                            legacy_reader=legacy_reader,native_step=native_step)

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
        if native_provider is not None and kind in ('nexus','nexus_read') and op in unified_jobs:
            native_op=unified_jobs[op]['native_operation']
            if native_op in granted and gateway.state(native_op)==('VERIFIED',):
                grant=granted[native_op];resource=resolve(grant['target']);worker,account=principal()
                with transaction(gateway.path) as db:
                    custody=db.execute('SELECT worker,account,epoch FROM custody WHERE target=?',(resource.key(),)).fetchone()
                if custody!=(worker,account,grant['epoch']):raise PermissionError('Current executing custody required')
                native_provider.observe(native_op,resource.key())
        if kind=='mastery_query' and op in restored_jobs:
            result=restored_reader.query(restored_jobs[op])
        elif kind in ('nexus','nexus_read') and unified is not None and op in unified_jobs:
            result=unified.run(op) if kind=='nexus' else unified.retrieve(op)
        elif kind=='native' and op in granted and op not in unified_native:
            grant=granted[op]
            result=dispatch_native(secure_host=host,op=op,**grant)
        elif kind=='supervised' and op in jobs:
            from ..transcript_supervised_host import execute_supervised
            job=jobs[op]
            permit=Permit(op,job['target'],job['epoch'],'host.create',digest(job['payload']))
            result=execute_supervised(request=GuardedRequest(host,cortex_read,permit),**job['arguments'])
        elif kind=='assessment' and op in provenance_jobs:
            result=provenance_adapter.assess(op,provenance_jobs[op])
        elif kind=='historical_citation' and op in historical_jobs:
            result=provenance_adapter.historical_citations(historical_jobs[op])
        else:
            raise PermissionError('Operation not provisioned for this configuration')
        return json.dumps(result,sort_keys=True,allow_nan=False).encode('utf-8')
    return handle
