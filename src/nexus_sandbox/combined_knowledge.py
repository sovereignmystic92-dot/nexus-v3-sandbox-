"""Read-only, in-memory adapter for supervised CSF, Timeline and Mastery review."""
from dataclasses import asdict
from hashlib import sha256
import json

from .csf_notional_intake import prepare_source_receipt
from .csf_source_intake import prepare_findings
from .knowledge_mastery_cycle import prepare_learning_cycle
from .offline_timeline import TimelineSource, compare_events


def bind_comparison(envelope, left, right, *, relation, supporting_sources=()):
    """Events are (DateEvidence, start_byte, end_byte), with half-open UTF-8 spans."""
    if relation not in {"analogy", "chronology_only"}:
        raise ValueError("only analogy and chronology supported")
    sources = {}
    for item in (envelope, *supporting_sources):
        source = TimelineSource(item["document_id"], item["source_revision"], item["transcript"].encode())
        if source.digest != item["expected_sha256"] or source.path in sources:
            raise ValueError("source pin mismatch or duplicate document")
        sources[source.path] = source
    if set(sources) != {left[0].path, right[0].path}:
        raise ValueError("comparison endpoints do not match supplied documents")
    comparison = compare_events(sources, left[0], right[0])
    receipt = dict(schema="nexus.offline.timeline-comparison.v1", relation=relation,
                   timeline_relation=comparison["relation"], order=comparison["order"])
    for name, (event, start, end) in (("left", left), ("right", right)):
        data = sources[event.path].data
        literal_end = event.start + len(event.value.encode())
        if (type(start) is not int or type(end) is not int or
                not 0 <= start <= event.start < literal_end <= end <= len(data)):
            raise ValueError("event span does not enclose date")
        passage = data[start:end]
        passage.decode("utf-8")  # Reject split code points at either boundary.
        if " " in event.value:
            precision = "month"
        else:
            precision = ("year", "month", "day")[event.value.count("-")]
        receipt[name] = dict(**asdict(event), literal_end=literal_end, precision=precision,
                             event_start=start, event_end=end, event_sha256=sha256(passage).hexdigest())
    encoded = json.dumps(receipt, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    return dict(receipt, sha256=sha256(encoded).hexdigest())


def prepare_combined(envelope, claims, left, right, *, relation, mastery, supporting_sources=()):
    """Verify prebound references before invoking the offline Mastery gate with writes disabled."""
    receipt = bind_comparison(envelope, left, right, relation=relation,
                              supporting_sources=supporting_sources)
    if any(claim.get("causal_links") for claim in claims.values()):
        raise ValueError("causal links outside this comparison")
    findings = prepare_findings(envelope, claims)
    refs = sorted([f["payload_sha256"] for f in findings] + [receipt["sha256"]])
    source_refs = sorted({left[0].path, right[0].path})
    for record in (mastery["candidate"], *mastery["history_records"]):
        if sorted(record["source_refs"]) != source_refs or sorted(record["evidence_refs"]) != refs:
            raise ValueError("mastery comparison evidence mismatch")
    route = mastery["route_record"]
    if (route["source_id"], route["source_revision"], route["source_sha256"],
            route["output_source_id"], route["output_source_sha256"]) != (
            envelope["document_id"], envelope["source_revision"], envelope["expected_sha256"],
            envelope["document_id"], envelope["expected_sha256"]):
        raise ValueError("mastery route source mismatch")
    state = dict(mastery, archive_readback_verified=False, cortex_authority_verified=False)
    return dict(comparison=receipt, finding_digests=[f["payload_sha256"] for f in findings],
                mastery=prepare_learning_cycle(**state))


def prepare_tiered(envelope, claims, *, source_class, temporal=None):
    """Prepare source-bound Mastery assessment and synthesis, never promotion.

    The supervised host supplies the archive binding, source classification and
    saved annotations. This function verifies bytes, not host authorization or
    the truth of a claim. An omitted date comparison holds only Timeline.
    Supplied but invalid date evidence fails validation, not silently on hold.
    """
    if source_class not in {"fiction_commentary", "documentary_source"}:
        raise ValueError("explicit source classification required")
    source = prepare_source_receipt(envelope)
    claims = {} if claims is None else claims
    if type(claims) is not dict:
        raise ValueError("saved claim mapping required")
    if claims and source_class == "fiction_commentary":
        for claim in claims.values():
            if (type(claim) is not dict or claim.get("causal_links") or
                    claim.get("confidence_level") != "unassessed"):
                raise ValueError("fiction cannot establish empirical evidence")
    findings = prepare_findings(envelope, claims) if claims else []
    candidates = [
        dict(finding_id=f["payload"]["finding_id"], evidence_sha256=f["payload_sha256"],
             assertion=f["payload"]["assertion"], domain_id=f["payload"]["domain_id"],
             scope=("fictional_illustration_only" if source_class == "fiction_commentary"
                    else "source_attributed_unreviewed"))
        for f in findings
    ]
    result = dict(
        schema="nexus.offline.knowledge-tiers.v1",
        source=dict(id=source["document_id"], url=source["source_url"],
                    revision=source["source_revision"], sha256=source["content_digest"],
                    classification=source_class),
        assessment=dict(status="ASSESSED_FOR_REVIEW", candidate_count=len(candidates),
                        domains=sorted({x["domain_id"] for x in candidates}),
                        novelty="NOT_COMPARED", contradictions="NOT_COMPARED"),
        synthesis=dict(status="CANDIDATE_ONLY" if candidates else "NO_ANNOTATED_CANDIDATES",
                       candidates=candidates),
        timeline=dict(status="HELD_NO_DATE_COMPARISON"),
        durable_learning=dict(status="HELD", reason=(
            "FICTION_NOT_EMPIRICAL_EVIDENCE" if source_class == "fiction_commentary"
            else "REQUIRE_EXISTING_REVIEW_AND_GATEWAY")),
        provider_writes=0,
    )
    if temporal is not None:
        if type(temporal) is not dict or set(temporal) != {
                "left", "right", "relation", "supporting_sources"}:
            raise ValueError("explicit comparison binding required")
        if source_class == "fiction_commentary":
            raise ValueError("fiction cannot supply documentary Timeline evidence")
        result["timeline"] = dict(
            status="COMPARISON_PREPARED", comparison=bind_comparison(envelope, **temporal))
    return dict(result, sha256=sha256(json.dumps(
        result, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        allow_nan=False).encode()).hexdigest())
