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


def execute_local_shadow(*, journal_path, memory_path, prepared, source_page,
                         source_sha256, analysis_gate, read_archive):
    """Exercise the supervised workflow with isolated SQLite memory and no live writer."""
    from pathlib import Path

    from .sqlite_memory_transport import SQLiteMemoryTransport
    from .transcript_supervised_host import execute_supervised

    if Path(journal_path).resolve() == Path(memory_path).resolve():
        raise ValueError("shadow memory and journal require distinct paths")

    package = prepare_shadow_handoff(
        prepared=prepared, source_page=source_page, source_sha256=source_sha256,
        archive_observation=read_archive(source_page, source_sha256),
        analysis_gate=analysis_gate,
    )
    prefix = f"NEXUS_SOURCE_PAGE={source_page}\nNEXUS_SOURCE_SHA256={source_sha256}\n"
    if not package["output_text"].startswith(prefix):
        raise ValueError("analysis output lacks the supervised source header")

    owner = "memory-forge-local-shadow"
    memory = SQLiteMemoryTransport(memory_path)

    def request(operation, payload):
        if operation == "archive_read":
            return read_archive(payload["page_id"], payload["source_sha256"])
        name = payload["name"]
        if name != package["output_id"]:
            raise ValueError("shadow output identity mismatch")
        if operation == "cortex_get":
            observed = memory.get(name)
            if observed is None:
                return None
            return dict(name=name, owner=owner, id=observed.id,
                        version=observed.version, content=observed.content)
        if operation == "cortex_create" and payload["expected_owner"] == owner:
            memory.create(name, payload["content"], ())
            return None
        raise ValueError("unsupported shadow operation")

    receipt = execute_supervised(
        journal_path=journal_path, prepared=prepared, source_page=source_page,
        source_sha256=source_sha256, output_name=package["output_id"],
        analysis=package["output_text"][len(prefix):], expected_owner=owner,
        request=request, allow_create=True, analysis_gate=analysis_gate,
    )
    return dict(receipt, idempotency_key=package["idempotency_key"],
                destination="isolated_sqlite_shadow")
