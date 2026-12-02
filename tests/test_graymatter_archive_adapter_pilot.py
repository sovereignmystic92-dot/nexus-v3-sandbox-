import sys, unittest, io, zipfile, json, hashlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from graymatter_archive_adapter import inspect_archive

PARENT = "a" * 64
def archive(rows=None, parent=PARENT, revision=None):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("receipts.json", json.dumps(rows if rows is not None else [["key","new","fact","claim"]]))
        z.writestr("lineage.json", json.dumps({"predecessor_sha256":parent}))
        z.writestr("revision.json", json.dumps(revision or {"old_id":"old","new_id":"new"}))
        z.writestr(".graymatter/gray.db", b"fixture")
        z.writestr(".graymatter/vectors/fixture.gob", b"fixture")
    return b.getvalue()

def inspect(raw, parent=PARENT):
    return inspect_archive(raw, expected_parent=parent, expected_digest=hashlib.sha256(raw).hexdigest())

class AdapterTests(unittest.TestCase):
    def test_valid(self):
        result = inspect(archive())
        self.assertEqual(len(result["records"]), 1)
        self.assertFalse(result["native_verified"])
        self.assertFalse(result["historical_revision_verified"])
    def test_parent(self):
        with self.assertRaises(ValueError): inspect(archive(parent="b"*64))
    def test_duplicate(self):
        with self.assertRaises(ValueError): inspect(archive(rows=[["key","new","fact","claim"]]*2))
    def test_revision(self):
        with self.assertRaises(ValueError): inspect(archive(revision={"old_id":"old","new_id":"missing"}))
    def test_digest(self):
        with self.assertRaises(ValueError): inspect_archive(archive(), expected_parent=PARENT, expected_digest="0"*64)

if __name__ == "__main__":
    unittest.main()
