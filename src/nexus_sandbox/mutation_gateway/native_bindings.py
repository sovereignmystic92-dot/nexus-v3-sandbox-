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
