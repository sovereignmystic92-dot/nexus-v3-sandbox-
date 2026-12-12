"""Bind revision evidence to exact local graph records, not external truth."""
from contextlib import closing
import hashlib, json, sqlite3
from pathlib import Path
from .nexus_revision import append

def bind(graph, keys,*,checkpoint=None):
    if not keys or len(set(keys)) != len(keys): raise ValueError('unique evidence keys required')
    with closing(sqlite3.connect(Path(graph).resolve().as_uri()+'?mode=ro',uri=True)) as db, db:
        from .checkpoint import CheckpointGuard,CheckpointHeld
        if type(checkpoint) is not CheckpointGuard:raise CheckpointHeld("Mandatory source checkpoint required")
        db.execute("BEGIN");checkpoint.validate_source(graph,db)
        result=[]
        for key in keys:
            row=db.execute('SELECT n.key,n.fact_id,n.evidence,n.claim,c.checkpoint_sha256 FROM nodes n JOIN claim_confidence c USING(key) WHERE n.key=?',(key,)).fetchone()
            if row is None: raise ValueError('unknown evidence key')
            raw=json.dumps(row,ensure_ascii=False,separators=(',',':'))
            result.append(json.dumps({'key':key,'record_sha256':hashlib.sha256(raw.encode()).hexdigest(),'checkpoint':row[-1],'scope':'local archived record only'},sort_keys=True))
        return result

def revise(graph,ledger,subject,analysis,keys,expected_parent=None,*,checkpoint=None):
    from .checkpoint import BoundCheckpoint,CheckpointHeld
    if type(checkpoint) is not BoundCheckpoint:raise CheckpointHeld("Mandatory bound checkpoint required")
    return append(graph,ledger,subject,analysis,bind(graph,keys,checkpoint=checkpoint.guard),expected_parent,checkpoint=checkpoint)
