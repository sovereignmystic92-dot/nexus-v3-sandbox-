"""Synthetic authenticated receipts ONLY; never a provider acceptance fixture."""
import hashlib,hmac
from nexus_sandbox.evidence_reader import EvidenceReader,fingerprint,proof_bytes
KEY=b'synthetic-offline-test-key-not-a-credential'
def reader(fn,capability,reader_id=None):
 def fetch(q):
  payload=fn(*q['arguments'])
  proof={k:q[k] for k in ('nonce','provider','principal','reader_id','capability')}
  proof.update(arguments_sha256=fingerprint(q['arguments']),payload_sha256=fingerprint(payload))
  return dict(payload=payload,proof=proof,mac=hmac.new(KEY,proof_bytes(proof),hashlib.sha256).hexdigest())
 return EvidenceReader(fetch,verification_key=KEY,provider='synthetic',principal='synthetic-host',
  reader_id=reader_id or capability,capability=capability,advertised_capabilities=[capability])
def signed_reply(q,payload):
 proof={k:q[k] for k in ('nonce','provider','principal','reader_id','capability')}
 proof.update(arguments_sha256=fingerprint(q['arguments']),payload_sha256=fingerprint(payload))
 return dict(payload=payload,proof=proof,mac=hmac.new(KEY,proof_bytes(proof),hashlib.sha256).hexdigest())
