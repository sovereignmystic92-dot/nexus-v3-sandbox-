"""Isolated pilot: portable, explicit analytical relationships."""
import hashlib
import json

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()

def build(receipts, proposals):
    active = {r[1]: r for r in receipts}
    if len(active) != len(receipts):
        raise ValueError("duplicate fact identity")
    edges = {}
    for p in proposals:
        a, b = p["from"], p["to"]
        if a == b or a not in active or b not in active:
            raise ValueError("invalid endpoints")
        if not p["relation"].strip() or not p["rationale"].strip():
            raise ValueError("missing analytical basis")
        key = hashlib.sha256(canonical([a,b,p["relation"]])).hexdigest()
        edge = {**p, "id": key, "status": "inferred",
                "evidence": [{"fact_id": f, "digest": hashlib.sha256(canonical(active[f])).hexdigest()} for f in (a,b)]}
        if key in edges and edges[key] != edge:
            raise ValueError("conflicting relationship")
        edges[key] = edge
    return {"version": 1, "edges": [edges[k] for k in sorted(edges)]}

def validate(graph, receipts):
    if graph.get("version") != 1:
        raise ValueError("unsupported graph version")
    proposals = [{k:e[k] for k in ("from","to","relation","rationale")} for e in graph["edges"]]
    if build(receipts, proposals) != graph:
        raise ValueError("graph evidence mismatch")

def traverse(graph, start, depth=2):
    if not 0 <= depth <= 8:
        raise ValueError("invalid traversal depth")
    seen = {start}
    frontier = {start}
    for _ in range(depth):
        nxt = set()
        for e in graph["edges"]:
            if e["from"] in frontier: nxt.add(e["to"])
            if e["to"] in frontier: nxt.add(e["from"])
        frontier = nxt - seen
        seen.update(frontier)
    return sorted(seen - {start})
