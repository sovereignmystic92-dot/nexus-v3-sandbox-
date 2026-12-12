"""Read-only evidence-first retrieval; graph associations do not establish causality."""
from contextlib import closing
import sqlite3, heapq, itertools, json
from pathlib import Path

def retrieve(path,start,mode='evidence',depth=4,*,checkpoint=None):
    if mode not in ('evidence','exploratory') or type(depth) is not int or not 0<=depth<=16: raise ValueError('invalid mode or depth')
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True)) as db, db:
        from .checkpoint import CheckpointGuard,CheckpointHeld
        if type(checkpoint) is not CheckpointGuard:raise CheckpointHeld("Mandatory source checkpoint required")
        db.execute("BEGIN")
        checkpoint.validate_source(path,db)
        db.row_factory=sqlite3.Row
        nodes={r['key']:dict(r) for r in db.execute('select * from nodes')}
        confidence={r['key']:dict(r) for r in db.execute('select * from claim_confidence')}
        if set(confidence)!=set(nodes): raise ValueError('confidence coverage mismatch')
        if start not in nodes: raise ValueError('unknown node')
        meta=dict(db.execute('select * from metadata'))
        if any(r['checkpoint_sha256']!=meta['checkpoint'] for r in confidence.values()): raise ValueError('confidence checkpoint mismatch')
        adj={k:[] for k in nodes}
        for r in db.execute('select e.*,t.kind,t.review_state,t.revision from edges e join edge_types t using(a,b) where t.revision=(select max(x.revision) from edge_types x where x.a=e.a and x.b=e.b) order by e.a,e.b'):
            if r['status']=='explicit_provenance' and r['review_state']=='source_bound': penalty=0
            elif mode=='exploratory' and r['status']=='inferred_review_pending' and r['review_state']=='provisional': penalty=1
            else: continue
            for a,b in ((r['a'],r['b']),(r['b'],r['a'])): adj[a].append((b,penalty,dict(r)))
    seq=itertools.count(); q=[(0,0,next(seq),start,[])]; best={}; results={}
    while q:
        cost,hops,_,k,route=heapq.heappop(q)
        if (k,hops) in best: continue
        best[k,hops]=cost
        if k not in results: results[k]={'record':nodes[k],'confidence':confidence[k],'factual_verification_required':confidence[k]['factual_confidence']!='verified','path':route,'provisional_edges':cost,'review_required':bool(cost)}
        if hops<depth:
            for b,p,e in adj[k]:
                heapq.heappush(q,(cost+p,hops+1,next(seq),b,route+[e]))
    return {'checkpoint':meta['checkpoint'],'revision':json.loads(meta['revision']),'lineage':json.loads(meta['lineage']),'mode':mode,'results':list(results.values()),'causal_status':'not established by graph traversal'}
