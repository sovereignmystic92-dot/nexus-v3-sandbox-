"""Offline, non-authoritative cross-module learning exchange.

Shares evidence-linked candidates, never credentials, grants, or policies.
"""
from dataclasses import dataclass

@dataclass(frozen=True)
class ExchangeDecision:
    status: str
    reason: str
    recipients: tuple[str, ...] = ()
    provider_writes: int = 0

def prepare_exchange(*, candidate, recipient_modules, active_constitution_revision):
    if type(candidate) is not dict or type(recipient_modules) not in (list, tuple):
        return ExchangeDecision("BLOCKED", "INVALID_INPUT")
    required = {"subject_id", "source_refs", "evidence_refs", "evaluation_ids",
                "constitution_revision", "contradiction_refs", "mastery_level"}
    if not required.issubset(candidate):
        return ExchangeDecision("BLOCKED", "MISSING_PROVENANCE")
    if candidate["constitution_revision"] != active_constitution_revision or not active_constitution_revision:
        return ExchangeDecision("BLOCKED", "STALE_CONSTITUTION")
    if candidate["contradiction_refs"]:
        return ExchangeDecision("BLOCKED", "UNRESOLVED_CONTRADICTION")
    if any(not isinstance(candidate[k], list) or not candidate[k] for k in
           ("source_refs", "evidence_refs", "evaluation_ids")):
        return ExchangeDecision("BLOCKED", "MISSING_EVIDENCE")
    if type(candidate["mastery_level"]) is not int or not 1 <= candidate["mastery_level"] <= 6:
        return ExchangeDecision("BLOCKED", "INVALID_MASTERY")
    forbidden = {"permissions", "credentials", "grants", "policy_override", "constitutional_change"}
    if forbidden.intersection(candidate):
        return ExchangeDecision("BLOCKED", "AUTHORITY_BOUNDARY")
    if not isinstance(candidate["subject_id"], str) or not candidate["subject_id"]:
        return ExchangeDecision("BLOCKED", "INVALID_SUBJECT")
    if any(type(x) is not str or not x for k in ("source_refs","evidence_refs","evaluation_ids") for x in candidate[k]):
        return ExchangeDecision("BLOCKED", "INVALID_EVIDENCE")
    if len(set(candidate["source_refs"])) != len(candidate["source_refs"]):
        return ExchangeDecision("BLOCKED", "DUPLICATE_SOURCE")
    if any(type(m) is not str or not m for m in recipient_modules):
        return ExchangeDecision("BLOCKED", "INVALID_RECIPIENT")
    recipients = tuple(sorted(set(recipient_modules)))
    if not recipients:
        return ExchangeDecision("BLOCKED", "NO_RECIPIENTS")
    return ExchangeDecision("CANDIDATE_READY_FOR_REVIEW", "NO_AUTOMATIC_PROMOTION", recipients)


class RestoredMasteryReader:
    """Read-only manifest-bound Mastery evidence entrypoint, no importer/writer.

    Reuses claim/exchange preparation. Native query and exact-record readers are
    host-provisioned authenticated ports, not a new search or reasoning engine.
    """
    FIELDS=frozenset(('id','name','content','version','archived','dependencies','owner',
                     'default_assignee','parent','inherit_permissions','created_at','updated_at'))

    def __init__(self,*,manifest,expected_manifest_sha256,payloads,namespace,engine_sha256,
                 query_reader,record_reader,authority_reader,principal,evidence_grade,model_identity=None):
        from .provenance_adapter import canonical,checksum,ProvenanceHeld
        from hashlib import sha256
        import json
        if checksum(manifest)!=expected_manifest_sha256:raise ProvenanceHeld('Frozen restoration manifest mismatch')
        if (set(manifest)!={'schema','payloads','root','record_count','dependency_count','parent_count'}
                or manifest['schema']!='nexus.restored-corpus.v1' or not namespace
                or not callable(principal) or evidence_grade not in ('synthetic','native_host_receipts')):
            raise ProvenanceHeld('Exact host restoration contract required')
        from .mutation_gateway.native_bindings import GRAY,GLEANN
        if engine_sha256 not in (GRAY,GLEANN):raise ProvenanceHeld('Pinned supported native engine required')
        self.manifest=json.loads(canonical(manifest));self.manifest_sha=expected_manifest_sha256
        self.namespace,self.engine,self.grade=namespace,engine_sha256,evidence_grade
        self.query_reader,self.record_reader,self.authority_reader=query_reader,record_reader,authority_reader
        self.principal=principal;self.model_identity=model_identity;self.records={};self.scopes={}
        if set(payloads)!={x['key'] for x in manifest['payloads']} or len(payloads)!=len(manifest['payloads']):
            raise ProvenanceHeld('Exact payload inventory required')
        def pairs(items):
            result={}
            for k,v in items:
                if k in result:raise ProvenanceHeld('Duplicate JSON key')
                result[k]=v
            return result
        names={}
        for entry in manifest['payloads']:
            if set(entry)!={'key','sha256','scope'} or entry['scope'] not in ('frozen_v89','supplemental_current'):
                raise ProvenanceHeld('Preserve frozen/supplemental scopes')
            raw=payloads[entry['key']]
            if type(raw) is not bytes or sha256(raw).hexdigest()!=entry['sha256']:
                raise ProvenanceHeld('Original payload bytes changed')
            obj=json.loads(raw.decode('utf-8'),object_pairs_hook=pairs)
            records=obj if type(obj) is list else [obj]
            for record in records:
                if (type(record) is not dict or set(record)!=self.FIELDS
                        or type(record['id']) is not str or not record['id']
                        or type(record['name']) is not str or not record['name']
                        or type(record['content']) is not str or type(record['version']) is not int or record['version']<1
                        or type(record['archived']) is not bool or type(record['inherit_permissions']) is not bool
                        or type(record['dependencies']) is not list or any(type(x) is not str for x in record['dependencies'])
                        or record['id'] in self.records or record['name'] in names):
                    raise ProvenanceHeld('Invalid/duplicate original source envelope')
                self.records[record['id']]=record;names[record['name']]=record['id']
                self.scopes[record['id']]=entry['scope']
        self.names=names
        if (len(self.records)!=manifest['record_count']
                or sum(len(r['dependencies']) for r in self.records.values())!=manifest['dependency_count']
                or sum(r['parent'] is not None for r in self.records.values())!=manifest['parent_count']
                or self.records.get(manifest['root']['id'],{}).get('version')!=manifest['root']['version']):
            raise ProvenanceHeld('Restoration count/root mismatch')
        for r in self.records.values():
            if any(n not in names for n in r['dependencies']) or (r['parent'] is not None and r['parent'] not in names):
                raise ProvenanceHeld('Dangling source dependency/parent')
        visited=set();active=set()
        def visit(id):
            if id in active:raise ProvenanceHeld('Restoration dependency cycle')
            if id in visited:return
            active.add(id)
            for n in self.records[id]['dependencies']:visit(names[n])
            active.remove(id);visited.add(id)
        for id in self.records:visit(id)

    def query(self,job):
        from .provenance_adapter import canonical,checksum,ProvenanceHeld
        from .evidence_reader import require_reader,ReaderHeld
        from .knowledge_mastery_claims import prepare_claim_candidates
        from hashlib import sha256
        if (type(job) is not dict or set(job)!={'query','limit'} or type(job['query']) is not str
                or not job['query'] or type(job['limit']) is not int or not 1<=job['limit']<=8):
            raise ProvenanceHeld('Exact host query/limit required')
        try:
            identities=[require_reader(self.query_reader,'restored_query'),require_reader(self.record_reader,'restored_record'),
                        require_reader(self.authority_reader,'restored_authority')]
        except ReaderHeld:
            return dict(status='HELD',reason='AUTHORIZED_RESTORED_READERS_UNAVAILABLE',provider_writes=0,cortex_calls=0)
        if type(self.model_identity) is not str or not self.model_identity:
            return dict(status='HELD',reason='PINNED_QUERY_MODEL_IDENTITY_UNAVAILABLE',provider_writes=0,cortex_calls=0)
        if len({r['reader_id'] for r in identities})!=3:raise ProvenanceHeld('Distinct reader roles required')
        worker,principal=self.principal()
        if any(type(value) is not str or not value.strip() for value in (worker,principal)):
            raise ProvenanceHeld('Verified worker and principal required')
        request=dict(namespace=self.namespace,manifest_sha256=self.manifest_sha,engine_sha256=self.engine,
                     query=job['query'],limit=job['limit'],model_identity=self.model_identity)
        def authorize(source_id=None):
            expected=dict(worker=worker,principal=principal,namespace=self.namespace,
                          manifest_sha256=self.manifest_sha,query_sha256=checksum(job),source_id=source_id)
            grant=self.authority_reader(expected)
            if (type(grant) is not dict or grant.get('binding')!=expected or grant.get('allowed') is not True
                    or type(grant.get('grant_ref')) is not str or not grant['grant_ref'].strip()):raise ProvenanceHeld('Effective restored read grant unavailable')
        authorize()
        response=self.query_reader(request)
        if (type(response) is not dict or canonical(response.get('binding'))!=canonical(request)
                or type(response.get('hits')) is not list or len(response['hits'])>job['limit']):
            raise ProvenanceHeld('Native query binding/cutoff mismatch')
        cache={}
        def read(id):
            if id in cache:return cache[id]
            if id not in self.records:raise ProvenanceHeld('Record outside frozen restoration')
            expected=self.records[id];authorize(id)
            reply=self.record_reader(self.namespace,id,expected['version'])
            if (type(reply) is not dict or reply.get('namespace')!=self.namespace or reply.get('engine_sha256')!=self.engine
                    or type(reply.get('native_id')) is not str or not reply['native_id'].strip()
                    or checksum(reply.get('record'))!=checksum(expected)):
                raise ProvenanceHeld('Native record/revision differs from frozen envelope')
            cache[id]=reply
            for name in expected['dependencies']:read(self.names[name])
            if expected['parent'] is not None:read(self.names[expected['parent']])
            return reply
        citations=[];candidates=[];seen=set()
        for ordinal,hit in enumerate(response['hits'],1):
            if (type(hit) is not dict or set(hit)!={'source_id','version','native_id','rank','vector_rank','start_byte','end_byte'}
                    or type(hit['rank']) is not int or type(hit['version']) is not int
                    or hit['rank']!=ordinal or type(hit['vector_rank']) is not int or hit['vector_rank']<1
                    or hit['source_id'] in seen):raise ProvenanceHeld('Exact distinct vector-backed hits required')
            seen.add(hit['source_id']);reply=read(hit['source_id']);record=reply['record'];raw=record['content'].encode('utf-8')
            start,end=hit['start_byte'],hit['end_byte']
            if (hit['version']!=record['version'] or hit['native_id']!=reply['native_id']
                    or type(start) is not int or type(end) is not int or not 0<=start<end<=len(raw) or end-start>8192):
                raise ProvenanceHeld('Wrong native version or evidence span')
            quote=raw[start:end].decode('utf-8')
            extraction=prepare_claim_candidates(raw,expected_sha256=sha256(raw).hexdigest(),source_id=record['id'],
                claims=[dict(claim_id='restored:'+record['id'],quote=quote,interpretation=quote,kind='narrator_claim')])
            if extraction.status!='CANDIDATES_FOR_REVIEW':raise ProvenanceHeld('Evidence excerpt not uniquely source-bound')
            candidates.extend(extraction.candidates)
            citations.append(dict(record_id=record['id'],record_version=record['version'],native_id=reply['native_id'],
                record_sha256=checksum(record),content_sha256=sha256(raw).hexdigest(),start_byte=start,end_byte=end,
                quote=quote,scope=self.scopes[record['id']],historical_source_revision=None,
                provenance='RESTORED_ENVELOPE_NOT_NEW_HISTORICAL_CERTIFICATION',
                dependencies=[dict(ordinal=i,id=self.names[n],version=self.records[self.names[n]]['version'],
                                   record_sha256=checksum(self.records[self.names[n]])) for i,n in enumerate(record['dependencies'])],
                parent=None if record['parent'] is None else self.names[record['parent']]))
        exchange=prepare_exchange(candidate=dict(subject_id=checksum(job),source_refs=sorted(seen),
            evidence_refs=[checksum(c) for c in citations],evaluation_ids=[checksum(response)],
            constitution_revision='restored-manifest:'+self.manifest_sha,contradiction_refs=[],mastery_level=1),
            recipient_modules=['Knowledge Mastery'],active_constitution_revision='restored-manifest:'+self.manifest_sha)
        result=dict(schema='nexus.restored-mastery-query.v1',status='EVIDENCE_PREPARED' if citations else 'ABSTAIN_NO_NATIVE_HITS',
            query=job,manifest_sha256=self.manifest_sha,namespace=self.namespace,engine_sha256=self.engine,
            evidence_grade=self.grade,model_identity=self.model_identity,reader_bindings=identities,citations=citations,candidates=candidates,
            dependency_readback=[dict(id=id,version=r['record']['version'],record_sha256=checksum(r['record'])) for id,r in sorted(cache.items())],
            exchange_status=exchange.status,answer_mode='SOURCE_ATTRIBUTED_EXTRACTS_NOT_NEW_SYNTHESIS',
            durable_learning='HELD_EXISTING_GATES',provider_writes=0,cortex_calls=0)
        return dict(result,sha256=checksum(result))
