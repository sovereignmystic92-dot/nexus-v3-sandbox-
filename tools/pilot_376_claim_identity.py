"""Pilot source-bound identity; no provider writes."""
import hashlib
import json
import re

def classify(records, source_id, source_digest, claim_id, text):
    if not source_id or not claim_id or not text or not re.fullmatch(r"[0-9a-f]{64}", source_digest):
        raise ValueError("invalid claim identity")
    key = hashlib.sha256(json.dumps([source_id, claim_id], ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
    fingerprint = hashlib.sha256(json.dumps([source_digest, text], ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
    matches = [r for r in records if r["key"] == key]
    if len(matches) > 1:
        raise ValueError("ambiguous active claim")
    if not matches:
        return {"action":"add","key":key,"fingerprint":fingerprint}
    old = matches[0]
    return {"action":"noop" if old["fingerprint"] == fingerprint else "review_revision","key":key,"fingerprint":fingerprint,"previous":old["fingerprint"]}
