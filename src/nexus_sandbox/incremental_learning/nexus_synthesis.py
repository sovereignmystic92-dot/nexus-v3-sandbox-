"""Conservative structured synthesis handoff; not an independent fact checker."""
from .nexus_confidence_retrieval import retrieve

def synthesis(path,start,mode='evidence',depth=4,*,checkpoint=None):
    data=retrieve(path,start,mode,depth,checkpoint=checkpoint)
    claims=[]
    for item in data['results']:
        r,c=item['record'],item['confidence']
        claims.append({'key':r['key'],'fact_id':r['fact_id'], 'archived_analysis':r['claim'], 'evidence':r['evidence'], 'confidence':dict(c), 'presentation':'Archived analysis; factual verification required' if item['factual_verification_required'] else 'Recorded as verified; independent verification not performed here', 'relationship_review_required':item['review_required'], 'relationship_path':item['path']})
    return {'knowledge_mastery':claims,'csf':{'causal_status':data['causal_status'],'hypotheses_only':True},'adaptive_timeline':{'checkpoint':data['checkpoint'],'revision':data['revision'],'lineage':data['lineage'],'historical_content_verified':False},'limitations':['Source receipt fidelity is not factual truth.','Graph traversal does not establish causation.','Historical content and original transcript fidelity are not independently verified by this layer.']}
