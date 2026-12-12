"""Pure plans for the pinned Atlas methods; never executes a native engine."""
import json
import re
from .gateway import digest

GRAY = '495a85145c8c5fd4b8dcf7a5cbfbe7b5004e60b9f29601aaf023860f6d12ea6d'
GLEANN = '02c2d3083466f16a39ef60847e7b4aaa42bf0139cb2870bcf68c45b768f27a19'
ROUTES = {'checkpoint.create':'forge.ingest', 'fact.create':'forge.ingest',
          'fact.revise':'forge.revise', 'graph.relationship':'forge.relationship',
          'index.rebuild':'forge.rebuild'}


def freeze(value):
    return json.loads(json.dumps(value, sort_keys=True, allow_nan=False))


def validate_payload(operation, payload):
    p = freeze(payload)
    if (operation not in ROUTES or type(p) is not dict
            or set(p) != {'schema','operation','source_bindings','native'}
            or p['schema'] != 'nexus.native-operation.v1' or p['operation'] != operation):
        raise PermissionError('Exact native operation binding required')
    sources = p['source_bindings']
    if type(sources) is not list or not sources:
        raise PermissionError('Source bindings required')
    ids = set()
    for s in sources:
        if (type(s) is not dict or set(s) != {'id','revision','sha256'}
                or any(type(s[k]) is not str or not s[k] for k in s)
                or not re.fullmatch('[0-9a-f]{64}', s['sha256']) or (s['id'],s['revision']) in ids):
            raise PermissionError('Invalid source binding')
        ids.add((s['id'],s['revision']))
    n = p['native']
    if type(n) is not dict:
        raise PermissionError('Native arguments required')
    return p


def plan_native(operation, payload):
    p = validate_payload(operation, payload)
    n = p['native']
    method = None
    profile = 'core'
    transport = 'mcp'
    readback = []
    preflight = {}
    if operation == 'checkpoint.create':
        if set(n) != {'agent_id','state'} or type(n['agent_id']) is not str or not n['agent_id']:
            raise PermissionError('Checkpoint arguments')
        method, profile = 'checkpoint_save', 'full'
        n = dict(agent_id=n['agent_id'], state=json.dumps(n['state'], sort_keys=True, allow_nan=False))
        readback = ['checkpoint_resume', 'independent Bolt checkpoint row']
    elif operation == 'fact.create':
        if (set(n) != {'agent_id','subject','text','source','quote'}
                or any(type(x) is not str or not x for x in n.values())):
            raise PermissionError('Core fact arguments and native citation required')
        method = 'memory_add'
        readback = ['memory_search exact ID/content hash', 'independent Bolt fact row']
    elif operation == 'fact.revise':
        if (set(n) != {'agent_id','action','target','target_type','text','source','quote'}
                or len(p['source_bindings']) < 2
                or n['action'] != 'update' or n['target_type'] != 'id'
                or any(type(x) is not str or not x for x in n.values())):
            raise PermissionError('Exact-ID core revision required; no text fallback')
        method = 'memory_reflect'
        readback = ['memory_search both historical IDs/content hashes', 'independent Bolt lineage rows']
    elif operation == 'graph.relationship':
        if (set(n) != {'index','nodes','edges'} or type(n['index']) is not str or not n['index']
                or type(n['nodes']) is not list or not n['nodes']
                or type(n['edges']) is not list or not n['edges']):
            raise PermissionError('Graph arguments')
        pins={(s['id'],s['revision'],s['sha256']) for s in p['source_bindings']}
        seen=set()
        try:
            for node in n['nodes']:
                a=node['attributes']
                if node['id'] in seen or (a['source_id'],a['source_revision'],a['source_sha256']) not in pins:
                    raise PermissionError('Graph source binding')
                seen.add(node['id'])
            if any(e['from'] not in seen or e['to'] not in seen for e in n['edges']):
                raise PermissionError('Dangling graph relationship')
        except (TypeError,KeyError):
            raise PermissionError('Incomplete graph source binding') from None
        method, profile = 'inject_knowledge_graph', 'full'
        readback = ['native graph traversal', 'independent SQLite graph rows', 'separate internal vector status']
    else:
        if (set(n) != {'index','docs','projected_files','model'}
                or n['model'] != 'bge-m3' or not n['index'] or not n['docs']):
            raise PermissionError('Separate index arguments')
        method, profile, transport = 'index build', None, 'cli'
        preflight=dict(projected_files=freeze(n['projected_files']),model=n['model'],
                       require_owned_loopback_embedding_service=True)
        n = ['index','build',n['index'],'--docs',n['docs'],'--mode','docs','--no-plugins',
             '--host','http://127.0.0.1:11434','--quiet']
        readback = ['exact passages', 'dense slots/generation', 'unchanged graph files']
    return dict(operation=operation, route=ROUTES[operation], transport=transport,
                engine_sha256=GLEANN if operation.startswith(('graph.', 'index.')) else GRAY,
                profile=profile, method=method, arguments=n,
                source_bindings=p['source_bindings'], readback=readback,
                payload_sha256=digest(p),preflight=preflight)


def _advertised(catalog, method):
    methods = catalog.get('methods')
    return type(methods) is list and method in methods


class NativeProviderBinding:
    """Host-only adapter for an EXISTING authorized native provider and readers.

    No authentication is acquired here. Verified host receipts must originate in
    the existing provider/authority trust boundary; labels alone grant nothing.
    Pass via configured_runtime's native_provider, never to a worker process.
    """
    def __init__(self, *, journal_path, service, catalog, authority, readback, invoke):
        from ..evidence_reader import require_reader
        from .gateway import transaction
        require_reader(catalog,'native_catalog');require_reader(authority,'native_authority')
        require_reader(readback,'native_operation_readback')
        if not service or not callable(invoke):raise PermissionError('Existing host binding required')
        if len({catalog.reader_id,authority.reader_id,readback.reader_id})!=3:
            raise PermissionError('Separate catalog, authority and readback roles required')
        self.path,self.service=journal_path,service
        self.catalog,self.authority,self.reader,self._invoke=catalog,authority,readback,invoke
        with transaction(self.path) as db:
            db.execute('CREATE TABLE IF NOT EXISTS native_provider_intents (operation TEXT PRIMARY KEY, context TEXT NOT NULL, authorization TEXT NOT NULL)')

    def send(self,resource,plan,context):
        from ..provenance_adapter import canonical,checksum
        from .gateway import transaction
        context=freeze(context)
        if set(context)!={'operation','worker','principal','target','epoch','route','payload_sha256','source_bindings'}:
            raise PermissionError('Exact executing context required')
        if (context['target']!=resource.key() or context['route']!=plan['route'] or context['payload_sha256']!=plan['payload_sha256']
                or context['source_bindings']!=plan['source_bindings']
                or type(context['epoch']) is not int or context['epoch']<1):
            raise PermissionError('Native dispatch context mismatch')
        if self.reader.principal==context['principal']:
            raise PermissionError('Independent readback principal required')
        catalog=self.catalog(self.service,plan['engine_sha256'],plan['profile'])
        if (type(catalog) is not dict or catalog.get('service')!=self.service
                or catalog.get('engine_sha256')!=plan['engine_sha256']
                or catalog.get('profile')!=plan['profile'] or not _advertised(catalog,plan['method'])
                or catalog.get('transport')!=plan['transport']):
            raise PermissionError('Pinned advertised native method unavailable')
        expected=dict(context,service=self.service,engine_sha256=plan['engine_sha256'],
                      method=plan['method'],profile=plan['profile'],transport=plan['transport'],reader_id=self.reader.reader_id)
        authority=self.authority(expected)
        if (type(authority) is not dict or canonical(authority.get('binding'))!=canonical(expected)
                or authority.get('allowed') is not True or type(authority.get('grant_ref')) is not str or not authority['grant_ref'].strip()
                or authority.get('effective_principal')!=context['principal']):
            raise PermissionError('Effective provider grant not established')
        authorization=dict(binding=expected,grant_ref=authority['grant_ref'],
                           effective_principal=authority['effective_principal'])
        with transaction(self.path) as db:
            db.execute('BEGIN IMMEDIATE')
            custody=db.execute('SELECT worker,account,epoch FROM custody WHERE target=?',(resource.key(),)).fetchone()
            reserved=db.execute('SELECT target,binding,state FROM ops WHERE id=?',(context['operation'],)).fetchone()
            if custody!=(context['worker'],context['principal'],context['epoch']) or reserved!=(resource.key(),digest([resource.key(),context['worker'],context['principal'],context['epoch'],context['route'],context['payload_sha256']]),'UNCERTAIN'):
                raise PermissionError('Original gateway reservation/custody required')
            if db.execute('SELECT 1 FROM native_provider_intents WHERE operation=?',(context['operation'],)).fetchone():
                raise PermissionError('Provider intent already retained; reconcile only')
            saved=dict(authorization,sha256=checksum(authorization))
            db.execute('INSERT INTO native_provider_intents VALUES(?,?,?)',
                       (context['operation'],canonical(context),canonical(saved)))
        # Intent is committed BEFORE the provider. A lost reply never reopens it.
        return self._invoke(self.service,freeze(plan),freeze(context))

    def observe(self,operation,target):
        from ..provenance_adapter import canonical,checksum
        from .gateway import transaction
        with transaction(self.path) as db:
            row=db.execute('SELECT context,authorization FROM native_provider_intents WHERE operation=?',(operation,)).fetchone()
        if row is None:raise PermissionError('Original native provider intent missing')
        try:
            context=json.loads(row[0]);saved=json.loads(row[1]);h=saved.pop('sha256')
            if (self.reader.principal==context['principal'] or checksum(saved)!=h or saved['binding']!={**context,**{k:saved['binding'][k] for k in ('service','engine_sha256','method','profile','transport','reader_id')}}
                    or context['operation']!=operation or context['target']!=target
                    or saved['binding']['service']!=self.service or saved['binding']['reader_id']!=self.reader.reader_id):
                raise ValueError()
        except (ValueError,TypeError,KeyError):raise PermissionError('Corrupt or rebound native provider intent') from None
        pin=saved['binding'];catalog=self.catalog(self.service,pin['engine_sha256'],pin['profile'])
        if (type(catalog) is not dict or catalog.get('service')!=self.service
                or catalog.get('engine_sha256')!=pin['engine_sha256'] or catalog.get('profile')!=pin['profile']
                or not _advertised(catalog,pin['method']) or catalog.get('transport')!=pin['transport']):
            raise PermissionError('Current pinned native reader catalog unavailable')
        authority=self.authority(saved['binding'])
        if (type(authority) is not dict or canonical(authority.get('binding'))!=canonical(saved['binding'])
                or authority.get('allowed') is not True or authority.get('grant_ref')!=saved['grant_ref']
                or authority.get('effective_principal')!=context['principal']):
            raise PermissionError('Native authority revoked or changed')
        with transaction(self.path) as db:
            custody=db.execute('SELECT worker,account,epoch FROM custody WHERE target=?',(target,)).fetchone()
            if custody!=(context['worker'],context['principal'],context['epoch']):raise PermissionError('Native custody changed')
        evidence=self.reader(operation,target)
        if (type(evidence) is not dict or canonical(evidence.get('authorization'))!=canonical(saved)
                or evidence.get('operation')!=operation or evidence.get('target')!=target
                or evidence.get('digest')!=context['payload_sha256']
                or evidence.get('terminal') is not True or evidence.get('attributed') is not True
                or type(evidence.get('provider_ref')) is not str or not evidence['provider_ref']):
            raise PermissionError('Independent native effect attribution unavailable')
        # Reader I/O runs without a journal lock. Linearize attribution only
        # after it returns: VERIFIED operations may legitimately change custody.
        # UNCERTAIN -> VERIFIED with the same binding is safe concurrent recovery.
        with transaction(self.path) as db:
            db.execute('BEGIN IMMEDIATE')
            custody=db.execute('SELECT worker,account,epoch FROM custody WHERE target=?',(target,)).fetchone()
            reserved=db.execute('SELECT target,binding,state FROM ops WHERE id=?',(operation,)).fetchone()
            retained=db.execute('SELECT context,authorization FROM native_provider_intents WHERE operation=?',(operation,)).fetchone()
            binding=digest([target,context['worker'],context['principal'],context['epoch'],context['route'],context['payload_sha256']])
            if (custody!=(context['worker'],context['principal'],context['epoch'])
                    or reserved is None or reserved[:2]!=(target,binding)
                    or reserved[2] not in ('UNCERTAIN','VERIFIED') or retained!=row):
                raise PermissionError('Native custody or operation changed during readback')
        return {k:evidence[k] for k in ('operation','target','digest','terminal','attributed','provider_ref','authorization')}
