"""Supervised local learning loop; proposals are not verified facts."""
from .nexus_synthesis import synthesis
from .nexus_bound_revision import revise

def run(graph, ledger, subject, proposal, evidence_keys, expected_parent=None,*,checkpoint=None):
    from .checkpoint import BoundCheckpoint,CheckpointHeld
    if type(checkpoint) is not BoundCheckpoint:raise CheckpointHeld('Mandatory bound checkpoint required')
    context = synthesis(graph, subject, mode='evidence',checkpoint=checkpoint.guard)
    allowed = {row['key'] for row in context['knowledge_mastery']}
    if not evidence_keys or not set(evidence_keys) <= allowed:
        raise ValueError('evidence must be in evidence-mode retrieval context')
    digest = revise(graph, ledger, subject, proposal, evidence_keys, expected_parent,checkpoint=checkpoint)
    return {'revision_digest': digest, 'context': context, 'status': 'provisional', 'evidence_keys': list(evidence_keys)}
