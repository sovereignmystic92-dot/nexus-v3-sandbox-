"""Conservative structured synthesis handoff; not an independent fact checker."""
from .nexus_confidence_retrieval import retrieve

def synthesis(path,start,mode='evidence',depth=4,*,checkpoint=None):
    data=retrieve(path,start,mode,depth,checkpoint=checkpoint)
    claims=[]
    for item in data['results']:
        r,c=item['record'],item['confidence']
        claims.append({'key':r['key'],'fact_id':r['fact_id'], 'archived_analysis':r['claim'], 'evidence':r['evidence'], 'confidence':dict(c), 'presentation':'Archived analysis; factual verification required' if item['factual_verification_required'] else 'Recorded as verified; independent verification not performed here', 'relationship_review_required':item['review_required'], 'relationship_path':item['path']})
    return {'knowledge_mastery':claims,'csf':{'causal_status':data['causal_status'],'hypotheses_only':True},'adaptive_timeline':{'checkpoint':data['checkpoint'],'revision':data['revision'],'lineage':data['lineage'],'historical_content_verified':False},'limitations':['Source receipt fidelity is not factual truth.','Graph traversal does not establish causation.','Historical content and original transcript fidelity are not independently verified by this layer.']}


def prepare_reconciliation_handoff(claims, *, verified_sources, authority_reader,
                                   lineage_reader, principal, checkpoint):
    """Prepare a provisional IL packet through the EXISTING claim adapter.

    No serialized-result trust, importer, approval, writer or new authority.
    Re-authorize each evidence source for the current host caller on every call.
    """
    from .checkpoint import required,CheckpointHeld,CheckpointGuard
    from ..knowledge_mastery_claims import prepare_reconciliation
    from ..provenance_adapter import checksum
    if type(checkpoint) is not CheckpointGuard:raise CheckpointHeld('Existing host checkpoint required')
    required(checkpoint,checkpoint.path)
    if principal()!=(checkpoint.binding['worker'],checkpoint.binding['principal']):
        raise CheckpointHeld('Consolidation caller differs from learning custody')
    result=prepare_reconciliation(claims,verified_sources=verified_sources,
        authority_reader=authority_reader,lineage_reader=lineage_reader,principal=principal)
    required(checkpoint,checkpoint.path)
    packet=dict(schema='nexus.il.reconciliation-handoff.v1',reconciliation=result,
                status='provisional',review_required=True,learning_approval=False,
                provider_writes=0,source_mutations=0,confidence_changes=0)
    return dict(packet,sha256=checksum(packet))
