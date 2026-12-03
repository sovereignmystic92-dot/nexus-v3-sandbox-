"""Select a unique verified memory head from trusted, independently verified receipts."""
import re

def select_head(receipts):
    nodes = {}
    children = {}
    for r in receipts:
        digest = r["digest"]
        if not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError("invalid digest")
        if r.get("verified") is not True or not r.get("verification_job") or not r.get("block"):
            raise ValueError("missing verification receipt")
        if digest in nodes and nodes[digest] != r:
            raise ValueError("conflicting receipt")
        nodes[digest] = r
    roots = []
    for digest, r in nodes.items():
        parent = r["parent"]
        if parent is None:
            roots.append(digest)
            if r["generation"] != 1:
                raise ValueError("invalid root generation")
        else:
            if parent not in nodes or r["generation"] != nodes[parent]["generation"] + 1:
                raise ValueError("invalid parent or generation")
            if r["parent_block"] != nodes[parent]["block"]:
                raise ValueError("parent block mismatch")
            if parent in children and children[parent] != digest:
                raise ValueError("ambiguous fork")
            children[parent] = digest
    if len(roots) != 1:
        raise ValueError("ambiguous root")
    head = roots[0]
    visited = {head}
    while head in children:
        head = children[head]
        if head in visited:
            raise ValueError("cycle")
        visited.add(head)
    if len(visited) != len(nodes):
        raise ValueError("disconnected lineage")
    return nodes[head]
