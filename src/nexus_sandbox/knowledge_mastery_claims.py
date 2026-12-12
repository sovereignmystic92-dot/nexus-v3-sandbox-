"""Offline, evidence-bound claim candidates from verified transcript bytes.

No model inference, external calls, reviewer impersonation, or promotion.
"""
import hashlib
from dataclasses import dataclass

ALLOWED_KINDS = frozenset(("narrator_claim", "fictional_lore", "inference", "scientific_claim"))
MAX_CLAIMS = 100

@dataclass(frozen=True)
class ClaimExtraction:
    status: str
    candidates: tuple = ()
    reason: str = ""
    provider_writes: int = 0
    mastery_promoted: bool = False

def prepare_claim_candidates(source: bytes, *, expected_sha256: str,
                             source_id: str, claims):
    """Bind explicitly proposed claim interpretations to exact UTF-8 spans.

    Source bytes must match the externally verified archive digest. Each claim
    carries a quote that occurs exactly once. All results require independent
    review and are candidates only.
    """
    if type(source) is not bytes or type(expected_sha256) is not str:
        return ClaimExtraction("BLOCKED", reason="INVALID_SOURCE")
    if hashlib.sha256(source).hexdigest() != expected_sha256:
        return ClaimExtraction("BLOCKED", reason="SOURCE_DIGEST_MISMATCH")
    try:
        text = source.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        return ClaimExtraction("BLOCKED", reason="INVALID_UTF8")
    if not isinstance(source_id, str) or not source_id.strip():
        return ClaimExtraction("BLOCKED", reason="MISSING_SOURCE_ID")
    if type(claims) not in (list, tuple) or not 1 <= len(claims) <= MAX_CLAIMS:
        return ClaimExtraction("BLOCKED", reason="INVALID_CLAIM_SET")
    result = []
    seen = set()
    for spec in claims:
        if type(spec) is not dict or set(spec) != {"claim_id", "quote", "interpretation", "kind"}:
            return ClaimExtraction("BLOCKED", reason="INVALID_CLAIM_SPEC")
        cid, quote, meaning, kind = (spec[k] for k in ("claim_id", "quote", "interpretation", "kind"))
        if any(type(x) is not str or not x.strip() for x in (cid, quote, meaning, kind)):
            return ClaimExtraction("BLOCKED", reason="EMPTY_CLAIM_FIELD")
        if cid in seen:
            return ClaimExtraction("BLOCKED", reason="DUPLICATE_CLAIM_ID")
        if kind not in ALLOWED_KINDS:
            return ClaimExtraction("BLOCKED", reason="UNKNOWN_CLAIM_KIND")
        if text.count(quote) != 1:
            return ClaimExtraction("BLOCKED", reason="EVIDENCE_NOT_UNIQUE")
        seen.add(cid)
        start = text.index(quote)
        byte_start = len(text[:start].encode("utf-8"))
        result.append({
            "claim_id": cid, "kind": kind, "interpretation": meaning,
            "source_id": source_id, "source_sha256": expected_sha256,
            "evidence_quote": quote, "byte_start": byte_start,
            "byte_end": byte_start + len(quote.encode("utf-8")),
            "review_status": "pending_independent_review",
            "truth_status": "unverified",
        })
    return ClaimExtraction("CANDIDATES_FOR_REVIEW", tuple(result))


def prepare_reconciliation(claims, *, verified_sources, authority_reader, lineage_reader, principal):
    """HOST-only advisory relation preparation over existing verified sources.

    Ports use existing EvidenceReader authentication; no source flags grant
    access/independence. No importer, writer, confidence update or inference
    engine. This function is not a worker-facing provisioning interface.
    """
    import itertools
    from .evidence_reader import require_reader
    from .provenance_adapter import VerifiedSource, ProvenanceHeld, checksum
    require_reader(authority_reader, 'reconciliation_authority')
    require_reader(lineage_reader, 'reconciliation_lineage')
    if not callable(principal):raise ProvenanceHeld('Authenticated host caller required')
    caller=principal()
    if (type(caller) is not tuple or len(caller)!=2
            or any(type(x) is not str or not x.strip() for x in caller)):
        raise ProvenanceHeld('Authenticated host caller required')
    fields = {'claim_id','source_id','source_revision','source_sha256','start_byte',
              'end_byte','passage_sha256','normalized_proposition','polarity','scope',
              'time','epistemic_class','review_state','authority_scope'}
    if type(claims) is not list or len(claims)>100 or type(verified_sources) is not dict:
        raise ProvenanceHeld('Bounded prebound reconciliation input required')
    visible = {}; lineage = {}
    for original in claims:
        if type(original) is not dict or set(original)!=fields:
            raise ProvenanceHeld('Exact claim contract required')
        # Deep copy before passing a mutable challenge to any host reader.
        import json
        c=json.loads(json.dumps(original,allow_nan=False))
        request=dict(worker=caller[0],principal=caller[1],claim_sha256=checksum(c),source_id=c['source_id'],
                     source_revision=c['source_revision'],source_sha256=c['source_sha256'],
                     authority_scope=c['authority_scope'])
        grant=authority_reader(request)
        if (type(grant) is not dict or grant.get('binding')!=request
                or type(grant.get('allowed')) is not bool):
            raise ProvenanceHeld('Bound read authorization unavailable')
        if grant['allowed'] is False:
            continue  # No count, content, lineage request or derived output leaks.
        if type(grant.get('grant_ref')) is not str or not grant['grant_ref'].strip():
            raise ProvenanceHeld('Effective evidence grant required')
        if (any(type(c[k]) is not str or not c[k].strip() for k in
                ('claim_id','source_id','source_sha256','passage_sha256',
                 'normalized_proposition','scope','time','authority_scope'))
                or c['polarity'] not in ('affirm','deny')
                or c['epistemic_class'] not in ('empirical','source_claim','inference','fiction')
                or c['review_state']!='pending_independent_review'
                or c['claim_id'] in visible):
            raise ProvenanceHeld('Invalid/duplicate authorized claim')
        source=verified_sources.get(c['source_id'])
        if (type(source) is not VerifiedSource or source.source_id!=c['source_id']
                or source.revision!=c['source_revision'] or source.archive_sha256!=c['source_sha256']):
            raise ProvenanceHeld('Original verified source/revision required')
        raw=source.text.encode('utf-8');start,end=c['start_byte'],c['end_byte']
        if (hashlib.sha256(raw).hexdigest()!=c['source_sha256']
                or type(start) is not int or type(end) is not int or not 0<=start<end<=len(raw)
                or hashlib.sha256(raw[start:end]).hexdigest()!=c['passage_sha256']):
            raise ProvenanceHeld('Changed source or passage binding')
        try:quote=raw[start:end].decode('utf-8')
        except UnicodeError:raise ProvenanceHeld('Split evidence code point') from None
        witness=lineage_reader(request)
        if (type(witness) is not dict or witness.get('binding')!=request
                or witness.get('state') not in ('verified','unknown')):
            raise ProvenanceHeld('Authenticated bound lineage required')
        if witness['state']=='verified' and (
                any(type(witness.get(k)) is not str or not witness[k].strip() for k in ('family_id','evidence_ref'))
                or type(witness.get('independent_of')) is not list
                or any(type(x) is not str or not x.strip() for x in witness['independent_of'])
                or witness['family_id'] in witness['independent_of']):
            raise ProvenanceHeld('Invalid verified family witness')
        # Missing historical revision remains explicit, never reconstructed.
        if source.revision is None:witness=dict(binding=request,state='unknown')
        lineage[c['claim_id']]=witness
        visible[c['claim_id']]=dict(c,quote=quote,source_evidence_ref=source.evidence_ref,
                                   source_class=source.source_class)
    relations=[]
    for left,right in itertools.combinations(sorted(visible),2):
        a,b=visible[left],visible[right];la,lb=lineage[left],lineage[right]
        relation,reason='UNRESOLVED','PROPOSITION_OR_LINEAGE_UNESTABLISHED'
        same_scope=(a['scope'],a['time'])==(b['scope'],b['time'])
        comparable=(a['normalized_proposition']==b['normalized_proposition'] and same_scope
                    and (a['epistemic_class'],a['source_class'])==(b['epistemic_class'],b['source_class']))
        empirical=all(c['epistemic_class']=='empirical' and c['source_class']=='documentary_source' for c in (a,b))
        known=la['state']==lb['state']=='verified'
        if known and la['family_id']==lb['family_id']:
            relation,reason='SAME_FAMILY','ONE_ORIGIN_NOT_INDEPENDENT_SUPPORT'
        elif known and comparable and a['polarity']!=b['polarity']:
            relation,reason='POTENTIAL_CONFLICT','OPPOSING_SCOPED_ASSERTIONS_REVIEW_REQUIRED'
        elif (known and comparable and empirical and a['polarity']==b['polarity']
                and lb['family_id'] in la['independent_of'] and la['family_id'] in lb['independent_of']):
            relation,reason='INDEPENDENT_SUPPORT','RECIPROCAL_VERIFIED_FAMILY_WITNESSES'
        if not same_scope and relation!='SAME_FAMILY':reason='DIFFERENT_SCOPE_OR_TIME'
        # A same-family pair may also disagree. Preserve that advisory conflict
        # separately instead of letting dedup hide an opposing source assertion.
        kinds=[(relation,reason)]
        if relation=='SAME_FAMILY' and comparable and a['polarity']!=b['polarity']:
            kinds.append(('POTENTIAL_CONFLICT','OPPOSING_SCOPED_ASSERTIONS_REVIEW_REQUIRED'))
        for kind,why in kinds:
            body=dict(left=left,right=right,relation=kind,reason=why,
                      citations=[visible[left],visible[right]],
                      lineage=[dict(state=w['state'],family_id=w.get('family_id') if w['state']=='verified' else None,
                                    evidence_ref=w.get('evidence_ref') if w['state']=='verified' else None) for w in (la,lb)],
                      independent_support=kind=='INDEPENDENT_SUPPORT',
                      advisory_only=True,confidence_change=0)
            relations.append(dict(body,relation_id=checksum(body)))
    result=dict(schema='nexus.advisory-reconciliation.v1',
                caller=dict(worker=caller[0],principal=caller[1]),
                reader_bindings=[authority_reader.identity(),lineage_reader.identity()],
                claims=[visible[k] for k in sorted(visible)],relations=relations,
                provider_writes=0,durable_learning='HELD_EXISTING_GATES',
                confidence_changes=0,source_mutations=0)
    return dict(result,sha256=checksum(result))
