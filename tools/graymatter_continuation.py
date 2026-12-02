"""Validate a selected trusted native checkpoint without advancing its head."""
from graymatter_archive_adapter import inspect_archive
from shared_checkpoint import require, digest

def validate_continuation(raw, head, predecessor):
    require(head.get("verified") is True and predecessor.get("verified") is True, "unverified registry entry")
    require(type(head["generation"]) is int and type(predecessor["generation"]) is int, "invalid generation")
    require(head["generation"] == predecessor["generation"] + 1, "generation mismatch")
    require(head["parent"] == digest(predecessor["digest"]), "registry parent mismatch")
    require(head["parent_block"] == predecessor["block"], "registry block mismatch")
    result = inspect_archive(raw, expected_parent=predecessor["digest"], expected_digest=head["digest"])
    require(result["lineage"]["predecessor_block"] == predecessor["block"], "archive block mismatch")
    return result
