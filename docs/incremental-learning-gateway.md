# NX-IL-GATEWAY-01 — recovered advisory adapter

## Source and scope

Recovered `nexus-il-gateway-handoff.zip` exactly: SHA-256 `9402adbbedf818bae51f42e08477bd3bf83dbf851d66e74741e00bcd8002a8cb`. All ZIP entries passed integrity checks; all eleven `SHA256SUMS` entries matched. The package's earlier `gateway.py` transcription is preserved privately but **not** imported or published here. This patch imports the unchanged upstream `nexus_sandbox.mutation_gateway.gateway` from commit `49a73f89e82ed10ddc09966133332280d1ed62ad`, Git blob `4a08229549ad266b80db2136b5cf4ab096f2bbbe`, exact UTF-8 SHA-256 `de73bbfabfc4e86159993bdbf4c4afac7b9c186918f7c31222095ba1c49ca564` (4895 bytes). The original IL patch was stacked on that PR401 revision. NX-IL-COMPATIBILITY-01 reconciles this same IL branch with PR401 at78705c99e3843124016a6be168ab71b1975cd35c; the upstream gateway bytes and expected integrity hashes remain unchanged.

The eight recovered lifecycle, learning, revision, synthesis and retrieval modules retain their original advisory/provisional semantics. Imports are namespaced; connections now close explicitly on success, exception and early-return paths. The original legacy lifecycle module is retained only as a negative-control/reference: its rows never authorize the verified consumer and it is not an operational endpoint. No new memory engine, factual confidence promotion, provider deployment, grant, credential or paid dependency is introduced. Existing independent review, publication, CP02/CP09 and enhanced-intelligence restrictions remain in force. Recovering this bounded adapter does not activate wider incremental-learning or Meditate missions.

## Original-case reconciliation

The recovered two-module command executed 27 passing instances because importing `Acceptance` into the adapter test module caused its ten cases to be discovered twice. There are exactly **17 original distinct cases**: ten `Acceptance` methods and seven `Adapter` methods. The package runs unchanged against the exact upstream gateway. The integrated tests are `test_il_acceptance.py` and `test_il_gateway_adapter.py`; method names and assertions are retained, while fixtures provide mandatory checkpoints and real gateway reservations. Importing the acceptance module under a module alias removes duplicate discovery. Twenty-two additional gateway-pin/checkpoint/operational cases live in `test_il_checkpoints.py`; these are reported separately, never substituted for the original suite.

Python3.13.5 reproduced 45 unclosed-database warnings across the original 17-case run. Explicit close instrumentation independently found 73 connections opened and28 closed. The corrected 39-case run has zero database warnings with ResourceWarning treated as error; the instrumented run opens/closes1080 handles with no unclosed connections. Python3.12 alone would not establish absence of Python3.13's SQLite warnings.

## Mandatory checkpoint contract

The unchanged gateway journals intent before invoking a provider and retains UNCERTAIN until independent readback. The recovered prototype did not detect restoration of its entire ledger/gateway database to an older copy. Hashes stored solely inside that database cannot detect such rollback. This patch therefore requires a trusted host `CheckpointAuthority` **outside both ledger and gateway rollback domains**. No in-module default or permissive fallback exists. The adapter cannot prove physical independence, remote fencing or non-rollbackable custody from a callable or role label: these remain independent host acceptance requirements.

Provision existing authorized ports only:

- Authenticated `EvidenceReader` capability `learning_checkpoint_authority`, reading an authoritative `{version,state}` by fixed ledger identity.
- An existing durable, atomic conditional `compare_exchange(ledger_id, expected_version, new_state)` port. A reported success is independently read back; a lost acknowledgment is reconciled by read without retrying the write. Notion CAS support is **not** assumed.
- An independently authenticated `learning_checkpoint_readback` reader which establishes exact operation, target, payload digest, ledger identity/head, terminal attribution and provider reference. Different reader labels/shared fixture keys alone are not independent authority.
- Authenticated `learning_reviewer_authority` reader for current reviewer/grant/scope/revision/action authorization. A retained receipt HMAC is insufficient. Missing, revoked or rebound authority holds; never install a permissive default.
- Existing gateway/SecureHost custody, target/resource resolver, authenticated executing principal and operation-specific jobs. Route registration and host intents remain explicit. No transcript-specific authority is transferred to learning routes.

Checkpoint state binds ledger identity, declared worker, principal, exact target and custody epoch; generation, current canonical ledger head, pending intent and append-only consumed-operation references. Completed references bind original gateway operation/payload and are checked against the gateway database. Restoring only the ledger or only the gateway therefore holds before advisory selection or further adapter mutation. A missing, changed, malformed, unavailable or pending checkpoint also holds. No automatic bootstrap of an existing ledger, erased intent or missing checkpoint is permitted. Genesis must be separately established from an explicitly verified baseline by the existing authority; fixture initialization is not such production authority.

Receipt content/event and exact transition route are checked against the original reserved payload before any write; a valid signed receipt for another operation cannot substitute. Proposal writes bind the complete `revision_payload` (source synthesis, evidence references, analysis and parent) on the separate explicitly authorized `learning.revision` route. Every lifecycle mutation requires a host-created `BoundCheckpoint` backed by the exact original UNCERTAIN gateway reservation. Operational workers receive only the host-owned `LearningAdapter.execute(registered_operation_id)` selector, never the Python host object, mutable jobs, signing key, ports or authority provisioning factories. Jobs, destination and executing principal are checked; receipt/MAC/expected approval remain host-owned. Signed prototype metadata is not evidence of a real independent reviewer or effective provider grant. The deployment must use its existing authenticated reviewer/authority and isolation boundary; those are not installed here.

## Transaction and recovery sequence

1. Independently validate current checkpoint, custody, original completed-operation bindings and ledger snapshot; acquire the ledger transaction and verify the head again.
2. Apply the original provisional revision/lifecycle validation in that transaction. Before commit, conditionally retain the exact pending operation, source/current head, proposed head, payload digest and gateway binding in the external authority; independently read it back.
3. Commit the ledger. An exception before commit rolls back local writes but never clears an external pending intent.
4. Obtain independent committed-effect readback and conditionally advance generation/head once, retaining the consumed operation. Read the authoritative state back. Advisory selection still waits for independent gateway reconciliation; it remains held while any completed operation is UNCERTAIN or an unexplained new UNCERTAIN operation exists.
5. Reconcile the original gateway UNCERTAIN record through independent readback. Exact replay reuses verified completion with no second ledger mutation or checkpoint advancement.

A committed pending operation may be finalized through `CheckpointGuard.recover()` only when the current ledger head equals its exact proposed head, the original gateway reservation matches, and independent effect readback agrees. Recovery never reapplies the transition. A pending marker whose transaction did not commit, a rolled-back/tampered ledger, a missing original gateway operation or ambiguous readback stays held for the existing separately reviewed recovery process. Absence of an effect is not a retry permit; no intent or checkpoint is reset. Simultaneous candidates are serialized by the original gateway, ledger transactions and the authority's conditional update. Synthetic SQLite authority fixtures demonstrate those local contracts only, not production distributed CAS/exclusive custody or resilience when the authority itself is rolled back.

## Supporting source/revision paths

Graph retrieval, evidence binding, synthesis and learning-loop calls require the same validated ledger guard plus an explicit trusted source-graph pin. The graph pin covers metadata, node records, confidence, edges and edge-type revisions in one read transaction. Agreement between confidence rows and an internal metadata checkpoint alone is insufficient. Proposal append requires an exact gateway-bound checkpoint and keeps revisions provisional. Unsupported source changes, wrong parent, unknown checkpoint or missing reservation reject; no source graph or historical record is rewritten. Original source-fidelity/empirical and graph-causality limitations remain intact.

`verified_consumer.select` validates the checkpoint and ledger snapshot within its read transaction, validates all scoped signed lifecycle receipts and rejects superseded/tampered/legacy states. Successful output is only `advisory_candidate`; it never authorizes publication, factual promotion, operational action or external grants. Access outside the configured worker boundary (arbitrary host Python/filesystem write access) is not made safe by this library and must remain excluded by existing custody/isolation controls.

## Reproduction and handoff

Run from repository root:

```sh
PYTHONPATH=src:tests/unit python3.13 -X dev -W error::ResourceWarning -m unittest test_il_acceptance test_il_gateway_adapter -v
PYTHONPATH=src:tests/unit python3.13 -X dev -W error::ResourceWarning tools/check_il_regressions.py test_il_acceptance test_il_gateway_adapter test_il_checkpoints
PYTHONPATH=src python tools/validate.py
```

The audit tool rejects duplicate case IDs, records every case and explicitly checks every tracked SQLite connection closes; no warning suppression is installed. The new tests include ledger/gateway rollback, missing authority, conditional conflict/lost acknowledgment, pre/post-commit interruption, independent readback failure, exact/changed replay, competing callers, wrong principal, trusted graph-pin checks, the recovered revision flow, and fresh-process pending-effect recovery. Evidence is disposable synthetic/local only. Native service authorization, real conditional checkpoint custody and independent reviewer identity remain unverified; no live adapter is deployed or production acceptance claimed.

Athena: independently verify the original ZIP/manifest, pinned gateway blob, original-case mapping, source changes, checkpoint failure boundaries and exact candidate/test receipts. Then reconcile against current PR401 without merging it or this patch. Atlas may exercise the adapter only in the already authorized disposable lane once exact host/checkpoint authority is established. Preserve all uncertain journals and existing source records. No production rollout, paid services, acceptance bypass or automatic merge follows from these tests.


## NX-IL-COMPATIBILITY-01

Owner-mediated delivery; no autonomous-handoff credit. Exact starting heads:
PR401 `78705c99e3843124016a6be168ab71b1975cd35c`, PR402
`4956fb07140ab77bccf584744e4f5e69797578b8`. Reconciliation preserves both
histories on the existing PR402 branch; no PR401 or active Forge journal writes.
The original17 case methods/assertions and22 checkpoint cases remain intact.

Baseline reproduction: the low-level CheckpointGuard.observe returned evidence
when custody transferred during its callback. The operational LearningAdapter
already rejected this at its final validate; it did not return stale advisory
success. Observe now independently checks exact custody/operation binding after
reader and reviewer I/O, accepting only the original UNCERTAIN/VERIFIED operation.
No journal lock is held across reader I/O or provider callback.

A second baseline allowed advisory selection after reviewer revocation because
the original HMAC stayed valid. Lifecycle apply, final effect observation and
advisory reads now require a current authenticated reviewer receipt bound to
ledger/caller/epoch, full receipt digest, operation, revision, action, reviewer,
grant and scope. The effective reviewer must match the retained receipt and
remain distinct from the writer. Checks occur before pending intent, after
conditional authority advancement/before local commit, during recovery and
before returning advisory output. Revocation during pending advancement rolls
back the local effect but preserves the external intent as held; revocation
after commit preserves the effect and requires read-only reconciliation after
authority is restored. No intent reset or second effect is permitted.

`nexus_synthesis.prepare_reconciliation_handoff` calls the existing R003
preparation against current authenticated evidence/lineage roles for the bound
learning caller; it never trusts a serialized consolidation result by checksum
alone. Checkpoint validation brackets preparation. Its provisional packet keeps
both contradictory citations, historical/unknown revisions and authorized-only
family metadata with explicit review-required/no-approval status. Any approval
still requires the existing registered operation, host intent, exact payload,
reviewer authority and gateway/checkpoint path. No new writer or authority.

```sh
PYTHONPATH=src:tests/unit python -m unittest -v test_il_compatibility test_il_acceptance test_il_gateway_adapter test_il_checkpoints
PYTHONPATH=src:tests/unit python -X dev -W error::ResourceWarning tools/check_il_regressions.py test_il_acceptance test_il_gateway_adapter test_il_checkpoints test_il_compatibility
PYTHONPATH=src python tools/validate.py --output /tmp/il-compatibility.json
```

Acceptance disposition is evidence-scoped: IL-01/IL-02 have offline compatibility
and custody checks; IL-03 remains BLOCKED for a genuinely independent authority
outside BOTH rollback domains. Same-host separate-file CAS fixtures do not prove
that property. IL-04 has bounded revocation/rebinding tests, but independent
reviewer identity and atomic reviewer-generation enforcement at a real authority
remain unverified. Repeated read checks are NOT a distributed revocation fence.
IL-05 preserves conflicts and exact old provisional revision bytes in disposable
tests; complete native historical correction/current selection remains pending.
IL-06 filters restricted evidence/families through the R003 handoff; graph-wide
per-record native grants and downstream deployment remain unverified. IL-07
exercises provisional consolidation packet -> existing registered lifecycle ->
exact replay with one effect and rejects changed payloads; no native learning or
publication acceptance follows. Athena independently verifies the exact final
head. Keep CP02/CP09 and all production/publication/Meditate holds open.

## Retained advisory evidence withdrawal (December 13 continuation)

The scheduled register follow-up reproduced a distinct gap: current reviewer
approval did not imply current access to the underlying evidence. On the PR402
baseline, ten negative controls returned `advisory_candidate` after withdrawal,
with missing/mismatched evidence authority, or across read/custody changes.
Fresh reconciliation filtering alone did not revoke the older retained lesson.

`CheckpointGuard` now also accepts a host-only `evidence_authority` provisioned
as an authenticated `EvidenceReader` with capability `learning_evidence_authority`.
There is no permissive runtime default. The exact request binds existing ledger,
target, worker, principal and epoch, the signed receipt digest, revision, scope
and retained evidence reference. The trusted authority must independently resolve
the exact revision and its entire transitive source/dependency closure, including
current access to historical citations. It returns the identical request as
`binding`, boolean `allowed`, boolean `complete`, a nonempty effective `grant_ref`
and canonical SHA-256 `evidence_closure_sha256` covering exact source identities,
revisions and dependency bindings. Denied or incomplete closure, unknown binding,
unavailable reader or reader identity equal to the writer holds. This is a port
contract, not a new authority issuer or an installed native implementation.

`verified_consumer.select` checks this authority before and after its final
checkpoint read, requires the same complete grant/closure, and rechecks reviewer
authorization. Evidence I/O is followed by a local custody check. No source,
revision, historical receipt or external checkpoint is rewritten. An unaffected
lesson remains eligible; renewed legitimate access reuses the single retained
lifecycle effect. Retained HMACs and prior `advisory_candidate` strings are not
capabilities: every later use must call this guarded selection again. There is
no downstream action/publication endpoint in this module; historical `state()`
remains diagnostic, not use authorization. Host bindings must remain inaccessible
to untrusted workers under the existing configured boundary.

Seventeen new cases cover withdrawal with reviewer approval unchanged, selection
then later use, new-guard and fresh-process reads against persisted denied policy,
a separate unaffected lesson, missing/plain/wrong-bound/incomplete authority,
withdrawal during final checkpoint read, custody transfer during evidence I/O,
unavailable provider, changing closure, same principal, malformed grant/digest,
unchanged history/checkpoint and single-effect reinstatement. Existing54 IL cases
are preserved. All fixture policy readers and keys are explicitly synthetic.

```sh
PYTHONPATH=src:tests/unit python -m unittest -v test_il_withdrawal test_il_acceptance test_il_gateway_adapter test_il_checkpoints test_il_compatibility
PYTHONPATH=src:tests/unit python3.13 -X dev -W error::ResourceWarning tools/check_il_regressions.py test_il_withdrawal test_il_acceptance test_il_gateway_adapter test_il_checkpoints test_il_compatibility
PYTHONPATH=src python tools/validate.py --output /tmp/il-withdrawal.json
```

Repeated authorization reads are not an atomic distributed revocation fence.
No real closure authority, native enforcement, independent principal/key custody,
source-denial propagation through arbitrary downstream callers, or acceptance is
established. Native integration must supply the existing authorized exact-history
and per-record grant readers and enforce policy generation at actual use. Atlas's
privacy/authority hold, independent Athena acceptance and CP02/CP09 remain open.
