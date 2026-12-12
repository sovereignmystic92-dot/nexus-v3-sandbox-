# Separately scoped private runtime checkpoints

NX-IL-GATEWAY-02 continues the existing IL checkpoint work. The historical
`public_checkpoint`, `checkpoint_ledger`, `check_checkpoint_ledger.py` and
`tools/recovery_ledger.json` are recovered and unchanged. The pilot reference is
`pilot/shared-checkpoint-verifier` at
`8e4d0bb071ae9d06089aafcc82edd1b02452e122`. Legacy recovery remains the existing
Notion/Cortex copy and public-manifest protocol; no new provider is inserted into
that schema, accepted history or reset/upgrade path.

`runtime_checkpoint` reuses the existing canonical JSON/manifest hashing,
Gateway intent/custody/reconcile mechanism and authenticated EvidenceReader
roles. It is a host-only protocol adapter, not an authority issuer, server,
provider SDK, scheduler or production deployment. It exposes a registered
operation selector; workers must not receive the provisioning object, ports,
private jobs, salts, state or binding factories.

## Private/public boundary

The runtime scope has its own `nexus.runtime-checkpoint.v1` head, outside the
legacy recovery ledger. The public head contains only schema, opaque stream,
sequence, commitment and predecessor digest. It contains no ledger/operation
names, provider object IDs, learning data, manifests, assessment references,
private namespaces, timestamps or salts. Sequences and traffic still reveal
activity; Atlas must assess that metadata leakage and routing policy.

The private manifest binds exact caller/worker/epoch/ledger, provider service,
engine/namespace, pinned Atlas assessment identity/revision/digest/assessor,
operation, sequence, previous public head and full state. Retain the exact
manifest and 32-byte salt in the existing private host journal and private
provider. The commitment is SHA-256 of a versioned domain tag, the salt and the
existing canonical manifest bytes. Production salts must be independent CSPRNG
256-bit blinding nonces, retained before dispatch; the library does not generate
credentials or reconstruct lost salts. Same-intent replay reuses the original
salt; a new operation cannot reuse a retained salt in that journal. Public opaque
stream identifiers must not be unsalted hashes of guessable private names.

Always salting the new scope limits offline dictionary attacks on low-entropy
state/metadata. The salt is private blinding material, not an authentication key.
Disclosing it enables guesses; losing it blocks verification. This protocol does
not rewrite/re-salt the existing accepted legacy commitments. Historical
compatibility and source fidelity are preserved rather than silently migrating.

## Existing authorized host ports

- `runtime_public_head`: independently authenticated current `{revision,head}`.
- `runtime_checkpoint_witness`: independently authenticated current/floor
  `{stream,sequence,head_sha256}`, outside local rollback custody. This is a
  required existing protected-reference observation, not a newly issued local
  authority or proof that GitHub administration is independent.
- Atomic public `compare_exchange(stream, expected_revision, sanitized_head)`.
  An expected revision is an actual backend version token, not a source label.
- A private adapter with authenticated `runtime_private_catalog`,
  `runtime_private_privacy` and `runtime_private_record` readers, plus an existing
  retained-create-once host callback. Service/engine/namespace, exact commitment
  key, original operation, terminal attribution and provider reference are
  independently checked. Reader roles and existing verification material must
  be host-provisioned. Changed reader/provider/manifest/assessment holds.
- Existing Gateway custody assigned to the exact runtime target and caller,
  explicit route permission and immutable registered jobs. No automatic custody
  assignment, takeover, permissive approval or unregistered mutation exists.

The optional `GrayMatterPrivateCheckpoint` pins the existing Gray Matter engine
hash. **It is inactive.** Atlas must provide its actual privacy/isolation
assessment pin and authenticated assessment reader. The genuine host/native
mapping must advertise retained-create-once, exact historical read and operation
attribution; these are adapter requirements, not invented Gray Matter APIs.
`checkpoint_save`/`checkpoint_resume` names alone do not demonstrate those
semantics. No native method, external port or credential is installed here.

## Conditional advancement and recovery

1. Freshly authenticate current public head/witness and custody. Reject stale
   expected heads, unapproved privacy/capability bindings and salt reuse. Retain
   the full private intent; Gateway then reserves UNCERTAIN before effects.
2. Commit PRIVATE_INTENT before one private retained create. Independently read
   the exact commitment key and verify private identity, manifest, assessment,
   salted digest and predecessor. A lost private acknowledgment may be resolved
   by that exact attributable read, never a second create or text search.
3. Atomically reserve PUBLIC_INTENT in the existing journal before one backend
   CAS. Concurrent exact retries do not dispatch another CAS. A known/uncertain
   result is read back; PUBLIC_INTENT is reconciliation-only even if the old head
   remains. An absent result is not permission to retry. Pending/losing operations
   and orphan private records remain retained for reviewed reconciliation.
4. Independently verify current public witness and private record, reconcile
   the original Gateway effect and read the retained receipt. Exact concurrent
   completion reuses that receipt. Future exact replay walks authenticated
   predecessor records to prove the original checkpoint remains accepted.
5. Recheck frontier and custody after private I/O. Rollback to an older valid
   local/public file, unauthorized reset, altered manifest/provider or missing
   private record holds. Missing original journal or a crash before Gateway
   reservation requires review, not reconstructed intent or provider retry.

Private/public operations are not a distributed transaction. CAS linearizes
public acceptance; a losing cross-host contender may retain an unaccepted
private record. The original uncertain Gateway reservation remains held for
review. No negative/failed candidate is mislabeled accepted or silently deleted.
There is no automatic reset, takeover, lost-journal permit or new grant.

`read(ledger_id)` and `compare_exchange(ledger_id, expected_version, state)` can
serve the existing IL CheckpointAuthority contract only for exact host-registered
runtime jobs. An existing authenticated `learning_checkpoint_authority` state
reader must be provisioned separately. The adapter creates no signer or dynamic
job enrollment. Actual source/reviewer authorization-generation fencing and
runtime enrollment for IL pending/final phases still need reviewed host/native
integration; this is not a turnkey production authority.

## Observed protection and acceptance boundaries

Authenticated GitHub metadata reports the repository owner/admin, including
push/maintain rights. The one visible active `Main` ruleset targets only the
default branch, blocks deletion/non-fast-forward, requires PR/synthetic status,
has zero required approving reviews, no listed bypass actors and reports
`current_user_can_bypass=never`. Legacy protection GETs for main and the pilot
return403 `Resource not accessible by integration`. The pilot's complete
protection and installation-effective administration grants therefore remain
unverified; it is not presumed unprotected or protected. Admin ability to
reconfigure controls was not tested and cannot be treated as independent
custody. No rules, settings, existing pilot/protected reference, permissions or live
checkpoint were altered for this protection investigation. A separate draft
engineering branch carries source changes only.

Rollback detection depends on a genuinely current independent witness and
protected private record/history. Rolling back every authority/witness under
the same administrative custody cannot be detected from internal hashes alone.
Separate fixture databases and different declared reader labels do not prove
physical isolation, policy enforcement or independent principals. Native Gray
Matter acceptance, protected-ref custody and CP02/CP09 remain open.

## Reproduction and independent verification

```sh
PYTHONPATH=src:tests/unit python -m unittest -v test_runtime_checkpoint test_public_checkpoint test_checkpoint_ledger test_checkpoint_gate
PYTHONPATH=src:tests/unit python3.13 -X dev -W error::ResourceWarning tools/check_il_regressions.py test_runtime_checkpoint test_il_acceptance test_il_gateway_adapter test_il_checkpoints test_il_compatibility
PYTHONPATH=src python tools/validate.py --output /tmp/runtime-checkpoint-validation.json
```

Tests use disposable SQLite/reader fixtures, not native Gray Matter. They cover
conditional advancement, distinct and exact concurrent workers, stale heads,
private/public lost replies, actual process exits after each commit, fresh
process recovery, unchanged legacy ledger, identity/assessment substitution,
rollback/reset, privacy/capability refusal, sanitized errors and confidentiality.
Neither synthetic proofs nor owner/admin metadata satisfy independent native
acceptance. Athena verifies the exact candidate/evidence; Atlas supplies privacy,
isolation and actual supported native binding evidence before activation.
