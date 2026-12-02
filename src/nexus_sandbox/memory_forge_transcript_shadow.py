"""Prepare an evidence-bound Memory Forge shadow handoff without provider I/O."""
import hashlib
import json
from uuid import UUID

from .analysis_evidence import validate_analysis_evidence
from .transcript_ingestion_gate import plan_archive_resume


def prepare_shadow_handoff(*, prepared, source_page, source_sha256,
                           archive_observation, analysis_gate):
    """Return a package only after exact archive readback and analysis binding."""
    if str(UUID(source_page)) != source_page:
        raise ValueError("canonical archive page ID required")
    decision = plan_archive_resume(
        prepared, source_page, archive_observation,
        expected_source_sha256=source_sha256,
    )
    if decision["state"] != "ARCHIVE_VERIFIED":
        raise ValueError("complete archive readback required")
    if type(analysis_gate) is not dict or set(analysis_gate) != {
        "binding", "required_domains", "report"
    }:
        raise ValueError("structural analysis gate required")
    binding = analysis_gate["binding"]
    report = analysis_gate["report"]
    evidence_sha256 = validate_analysis_evidence(
        binding, analysis_gate["required_domains"], report,
    )
    if (binding["source_id"], binding["source_sha256"]) != (source_page, source_sha256):
        raise ValueError("analysis is bound to another source")
    identity = {
        "schema": "nexus.memory-forge.transcript-shadow.v1",
        "source_page": source_page,
        "source_sha256": source_sha256,
        "output_id": binding["output_id"],
        "output_sha256": binding["output_sha256"],
    }
    serialized = json.dumps(identity, sort_keys=True, separators=(",", ":"))
    return {
        **identity,
        "idempotency_key": hashlib.sha256(serialized.encode("utf-8")).hexdigest(),
        "analysis_evidence_sha256": evidence_sha256,
        "output_text": report["output_text"],
        "provider_writes_allowed": False,
    }
