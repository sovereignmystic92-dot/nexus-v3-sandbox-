"""Read-only legacy archive validation; native recovery is a separate gate."""
import hashlib, json, zipfile, io
from pathlib import PurePosixPath
from shared_checkpoint import records, digest, require

def inspect_archive(raw, *, expected_parent, expected_digest):
    actual = hashlib.sha256(raw).hexdigest()
    require(actual == digest(expected_digest), "archive digest mismatch")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        require(len(names) == len(set(names)), "duplicate archive path")
        require(not any(PurePosixPath(n).is_absolute() or ".." in PurePosixPath(n).parts or chr(92) in n for n in names), "unsafe archive path")
        require(sum(i.file_size for i in z.infolist()) <= 100_000_000, "archive exceeds pilot limit")
        require(z.testzip() is None, "corrupt archive")
        lineage = json.loads(z.read("lineage.json"))
        revision = json.loads(z.read("revision.json"))
        receipts = json.loads(z.read("receipts.json"))
        require(lineage["predecessor_sha256"] == digest(expected_parent), "parent mismatch")
        rows = []
        for row in receipts:
            require(isinstance(row, list) and len(row) == 4 and all(isinstance(v, str) and v.strip() for v in row), "invalid receipt")
            key, identity, fact, claim = row
            payload = json.dumps(row, ensure_ascii=False, separators=(",", ":")).encode()
            rows.append({"key": key, "id": identity, "sha256": hashlib.sha256(payload).hexdigest()})
        records({"records": rows})
        ids = {r["id"] for r in rows}
        require(revision["new_id"] in ids and revision["old_id"] not in ids and bool(revision["old_id"]), "invalid revision reference")
        require(bool(z.read(".graymatter/gray.db")) and any(n.startswith(".graymatter/vectors/") for n in names), "missing native store")
        return {"archive_sha256": actual, "records": rows, "lineage": lineage, "revision": revision, "native_verified": False, "historical_revision_verified": False}
