"""Local append-only analytical proposals; no factual promotion or provider writes."""
import sqlite3, json, hashlib
from pathlib import Path
from .nexus_synthesis import synthesis

def append(graph, ledger, start, analysis, evidence, expected_parent=None,*,checkpoint=None):
    if not isinstance(analysis,str) or not analysis.strip() or not isinstance(evidence,list) or not evidence or not all(isinstance(x,str) and x.strip() for x in evidence):
        raise ValueError('analysis and evidence references required')
    if Path(graph).resolve()==Path(ledger).resolve(): raise ValueError('separate ledger required')
    from .checkpoint import BoundCheckpoint,CheckpointHeld
    if type(checkpoint) is not BoundCheckpoint:raise CheckpointHeld("Mandatory bound checkpoint required")
    source=synthesis(graph,start,checkpoint=checkpoint.guard)
    payload={'subject':start,'analysis':analysis,'evidence_references':evidence,'source':source,'status':'provisional','parent':expected_parent}
    if checkpoint!=checkpoint.guard.bind(checkpoint.op,dict(revision_payload=payload),'learning.revision'):
        raise CheckpointHeld('Revision/source payload substitution denied')
    raw=json.dumps(payload,sort_keys=True,ensure_ascii=False,separators=(',',':'))
    digest=hashlib.sha256(raw.encode()).hexdigest()
    def apply(db):
        db.execute('CREATE TABLE IF NOT EXISTS revisions (digest TEXT PRIMARY KEY, subject TEXT NOT NULL, parent TEXT UNIQUE REFERENCES revisions(digest), payload TEXT NOT NULL)')
        db.execute('CREATE UNIQUE INDEX IF NOT EXISTS one_root ON revisions(subject) WHERE parent IS NULL')
        db.execute('PRAGMA foreign_keys=ON')
        existing=db.execute('SELECT payload FROM revisions WHERE digest=?',(digest,)).fetchone()
        if existing:
            if existing[0]!=raw: raise ValueError('digest conflict')
            return digest
        head=db.execute('SELECT digest FROM revisions r WHERE subject=? AND NOT EXISTS (SELECT 1 FROM revisions c WHERE c.parent=r.digest)',(start,)).fetchall()
        if head!=([(expected_parent,)] if expected_parent else []): raise ValueError('stale or ambiguous parent')
        db.execute('INSERT INTO revisions VALUES (?,?,?,?)',(digest,start,expected_parent,raw))
    checkpoint.apply(ledger,apply)
    return digest
