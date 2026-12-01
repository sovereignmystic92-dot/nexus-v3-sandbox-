"""Pure validation primitives; no provider writes or head mutation."""
import hashlib
import re
import json

def require(condition, message):
    if not condition:
        raise ValueError(message)

def digest(value):
    require(isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value), "invalid digest")
    return value

def records(manifest):
    result = {}
    ids = set()
    for row in manifest["records"]:
        key, identity = row["key"], row["id"]
        require(isinstance(key, str) and bool(key.strip()), "invalid key")
        require(isinstance(identity, str) and bool(identity.strip()), "invalid identity")
        require(key not in result and identity not in ids, "duplicate record")
        digest(row["sha256"])
        result[key] = row
        ids.add(identity)
    return result

def checkpoint_bytes(manifest, record_payloads):
    """Canonical envelope binds metadata and exact record bytes."""
    metadata = {k: v for k, v in manifest.items() if k != "sha256"}
    envelope = {"manifest": metadata, "records": {k: v.hex() for k, v in record_payloads.items()}}
    return json.dumps(envelope, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")

def verify_checkpoint(manifest, payload, predecessor=None, *, record_payloads):
    """Validate bytes and append-only continuity against a trusted predecessor.
    Provider readback and authorized head advancement are separate operations.
    """
    require(hashlib.sha256(payload).hexdigest() == digest(manifest["sha256"]), "payload mismatch")
    current = records(manifest)
    require(set(record_payloads) == set(current), "record payload coverage mismatch")
    for key, row in current.items():
        require(isinstance(record_payloads[key], bytes), "record payload must be bytes")
        require(hashlib.sha256(record_payloads[key]).hexdigest() == row["sha256"], "record content mismatch: " + key)
    require(payload == checkpoint_bytes(manifest, record_payloads), "checkpoint binding mismatch")
    require(type(manifest["generation"]) is int and manifest["generation"] >= 1, "invalid generation")
    if predecessor is None:
        require(manifest["generation"] == 1 and manifest["parent"] is None, "missing predecessor")
    else:
        require(manifest["generation"] == predecessor["generation"] + 1, "generation mismatch")
        require(manifest["parent"] == digest(predecessor["sha256"]), "parent mismatch")
        for key, row in records(predecessor).items():
            require(current.get(key) == row, "prior record missing or changed: " + key)
    return current
