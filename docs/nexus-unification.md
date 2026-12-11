# NX-UNIFICATION-01: supervised durable coordination

## Scope and architecture

This patch is stacked on PR400 at `5da0dbfadde4deef41ec5e390e1b7d918fed0c0b`. Main remained `88e4a917cb492451d251cfdf4086c382fa9f2909` during reconciliation. It leaves PR400 and Atlas's native stores unchanged. Rules 9–17, including transcript processing authority, remain applicable. This is integration code and offline evidence, not native acceptance or foundation control-point closure.

The existing trusted `provision_runtime` now accepts host-owned `unified_jobs`, `legacy_reader`, and `native_readback`. The worker sees only the existing `handle(bytes)` wire boundary. Select a registered run with `{"kind":"nexus","operation_id":"registered-run"}`; retrieve its retained receipts with `{"kind":"nexus_read","operation_id":"registered-run"}`. Additional worker fields, callbacks, grants, bindings and provider ports are rejected. Unified native grants cannot also be selected through the raw `native` worker selector.

`UnifiedNexus` coordinates existing `ProvenanceAdapter`, CSF `prepare_source`/`prepare_findings`, `compare_source_roles`, `prepare_tiered`, and the existing native dispatcher/SecureHost/Gateway. It implements no substitute knowledge engine, native storage engine, server, scheduler or credential acquisition. The trusted host must expose the wire handler through its existing isolated worker transport; arbitrary Python execution in the host process is outside that boundary.

The existing SQLite host journal retains immutable plan/source snapshots, source-verification holds, one source-ingestion identity, independent component receipts and source citations. Source verification precedes component preparation. Pure component preparation and receipt commit occur in a single local transaction; interruption rolls that transaction back. Each component has COMPLETED, HELD, FAILED or NOT_APPLICABLE state. Memory Forge can remain held while read-only analytical preparation completes. Missing temporal questions are NOT_APPLICABLE; invalid temporal evidence holds Timeline without disabling non-temporal work. Invalid CSF/Mastery preparation blocks native ingestion. Mastery completion means assessment/candidate preparation only: durable learning remains under existing review/publication gates.

Mastery retains the exact combined-adapter receipt plus source/CSF/Timeline receipt digests. The native handoff requires the exact verified source pins and snapshot, including limitations and available original legacy record fields. Checkpoints must contain `state={"nexus_source_snapshot": snapshot}`. Fact grants must use exact primary text and quote and `source=canonical(snapshot)`. Only already-authorized checkpoint/fact grants qualify for this ingestion step. A checkpoint grant cannot substitute for a fact grant. Graph relationships, core revisions and vector rebuilding remain separately authorized operations; graph and vector outcomes are never combined into a false success.

Before native dispatch the coordinator retains its dispatch claim. The existing gateway reserves the exact effect durably as UNCERTAIN before calling the provider. A lost response or exception causes read-only reconciliation, never blind resend. Fresh authenticated readback must match the retained gateway receipt and current custody. An exact concurrent retry can reuse VERIFIED state; a late held result cannot overwrite a completion. A crash between the coordinator claim and gateway reservation deliberately holds for review. There is no new recovery permit for that gap or for legacy UNCERTAIN operations.

Retrieval validates plan/snapshot and component digests and their operation/input bindings. A fresh process can retrieve citations, component outcomes and native receipt references without another mutation. This is durable exact-ID execution retrieval, not proof of native semantic search or cross-profile Memory Forge parity. Local journal files require the existing host's private custody, retention and backup policy; this patch does not demonstrate distributed filesystem fencing, Notion CAS or protection against arbitrary host administrators.

## Acceptance tracks

**Forward:** Exact native ID/body, independent retained provenance, expected source revision/digest and exact archived UTF-8 bytes are required. Missing/ambiguous revisions or altered bytes hold. The adapter never selects a historical revision from a content hash alone. The source record remains unchanged. Existing publication, archive custody, independent review, readback and recoverability gates still apply.

**Legacy:** The host pins available native ID/content digest/source ID/classification, available historical revision (or null) and documented limitations. Authenticated readback verifies available bytes; the original available record is retained. Missing historical metadata or URL does not itself block migration or assessment. `available-content-sha256:<digest>` identifies current captured bytes; it is explicitly **not** a historical revision. The existing intake adapter accepts this only through `provenance_track="legacy_available_capture"` with the exact digest token. No canonical URL is invented. Original historical metadata is preserved separately. Historical certification remains HELD; fiction remains illustrative. This admits labeled Haiti migration without claiming its original creation revision or promoting its claims.

Neither track creates grants, assigns custody or authorizes source publication. All real native execution is conditional on the already authorized disposable host/provider configuration. No production migration or Cortex cutover is installed.

## Athena corrections and authentication limits

Athena's PR400 comment `7611725132` identified a completion between the assessment's first and second transactions. Both reads now validate input hash/snapshot and recognize an exact COMPLETE receipt; retained receipts must validate digest, operation and input binding. A deterministic regression forces that interleaving. Changed-input and rebound/corrupt-receipt negatives remain tested.

Readers are no longer accepted merely because they are callable. `EvidenceReader` checks a nonce-bound MAC over typed argument/payload fingerprints plus provider, authenticated principal, reader identity and advertised capability. Provision it only with **existing authorized host verification material** and a real authenticated provider reader. No signer, real key or credential provisioning is installed. The sole signing helper uses an explicitly synthetic key in disposable tests. Authentication proves the host receipt, not the truth of provider data, effective provider permissions, organizational independence or exclusive key custody. Different reader IDs alone do not prove independent principals. Those are Atlas/Athena native acceptance obligations and remain open.

Historical citations require an advertised `historical_exact` authenticated capability and exact ID/native-version/body-hash/lineage checks. When it is absent, the result is UNAVAILABLE without invoking a fallback. The inventoried Gray Matter providers do not advertise this capability. Do not invent a method, use current search or raw storage as a protected historical citation API, or retry the legacy uncertain revision operation. Available citation identities persist; unavailable historical content stays explicitly unavailable.

## Reproduction

All new fixtures use synthetic content, synthetic authenticated host receipts and disposable SQLite stores. They are not the private Dune/Haiti texts and do not establish native acceptance.

```sh
PYTHONPATH=src python -m unittest discover -s tests/unit -p 'test_provenance_acceptance.py' -v
PYTHONPATH=src python -m unittest discover -s tests/unit -p 'test_unified_nexus.py' -v
PYTHONPATH=src:tests:. python -m unittest test_combined_knowledge test_offline_timeline test_tiered_knowledge test_knowledge_mastery_cycle test_knowledge_mastery_cortex_bridge
PYTHONPATH=src python tools/validate.py
```

The new tests include process death after an appended synthetic effect and before acknowledgment, fresh-process reconciliation, stale custody/conflicting workers, immutable input changes, source duplicates, wire bypass, wrong native handoffs, corrupted receipts, component failures, unavailable historical capabilities, nonce replay and authenticated-response tampering. The inherited original gateway, supervised gates, disaster recovery and knowledge regression tests remain in the broader suite. The 33-test Mastery command is reported separately, not added to a misleading unique grand total.

## Disposable native pilot and independent handoff

1. Athena reviews this exact patch and receipt inventory against PR400 and current main. Reconcile the existing registered Dune/Haiti fixture restrictions and independent review authority. Keep CP02/CP09 and Haiti durable publication open/held.
2. Atlas uses the existing private fixture packages and engine pins: Gray Matter `495a85145c8c5fd4b8dcf7a5cbfbe7b5004e60b9f29601aaf023860f6d12ea6d`; Gleann `02c2d3083466f16a39ef60847e7b4aaa42bf0139cb2870bcf68c45b768f27a19`. Reverify the actual advertised methods, authenticated identities, effective permissions, no-production mounts, disposable destination, exclusive writer assignment and independent reader/key custody. No new key/grant or paid service is authorized by this document. Missing prerequisites hold the native stage.
3. Bind the registered Dune source to the forward track only if exact archive provenance is already verified; retain `fiction_commentary`. For the eligible historical Haiti record, use the legacy track, exact available native bytes and source identity, null for genuinely missing historical revision, and its documented limitations. Two identical copies do not independently recover the creation revision. Do not rescan unchanged C04 evidence or touch DR008 restored records.
4. Prepare one host-owned job per fixture and a separately authorized disposable native grant. Use the exact source snapshot contract above; obtain actual operation IDs/target/custody generation from the existing assignment, not this document. Do not reuse an unresolved legacy operation. Bind source pins, principal/declared worker, destination, payload digest and native operation in the original gateway intent. Expose only the serialized handler.
5. Run `nexus`, independently read actual checkpoint/fact effects, then kill/reopen a fresh process using the same journal and grants. Repeat the exact selector. Check one attributed effect, verified original gateway receipt, unchanged source bytes/revision/digest, preserved citations and separate component states. Exercise post-append lost acknowledgment only inside the assigned disposable store. Never retry any uncertain native effect.
6. Retrieve with `nexus_read` from a fresh process. Atlas retains native response/readback/engine-version/custody receipts privately and registers their hashes. Athena independently verifies them, including the reader trust boundary and every held limitation. Graph and dense-index native pilots retain their separate outcomes; no historical-citation method is assumed available.

### Acceptance checklist

- [ ] Athena independent code/evidence review and current-main reconciliation.
- [ ] Atlas real advertised method/engine pins and disposable isolation attestation.
- [ ] Independently authenticated readers and effective grants; exclusive writer/key custody.
- [ ] Dune source archive/revision/digest, illustrative classification and publication holds.
- [ ] Haiti labeled legacy migration without invented historical certification.
- [ ] Actual native checkpoint/fact result and independent destination readback.
- [ ] Fresh-process native retrieval, interruption recovery and one-effect replay evidence.
- [ ] Persistent citations/relationships; unavailable historical content explicitly held.
- [ ] Separate graph/vector outcomes and preserved legacy UNCERTAIN operations.
- [ ] No CP02/CP09/foundation closure or Cortex cutover without their actual acceptance evidence.

Local regression results, exact head, file digests and private evidence receipt locations are recorded in the PR and Mission Register. Unchecked items above are intentionally not certified by offline tests. Coordination entries are handoffs, not proof that Athena or Atlas has executed them.

## Athena review 7612844334: deduplication and preparation recovery

Both static concerns were reproduced against `c4ac4e9e07c79dbcc181131a1d2fdb3613c5b28c`. Switching legacy/forward track, rotating the reader ID, or changing non-content metadata under another operation ID each allowed a second synthetic effect. A transient CSF failure stayed FAILED after dependency restoration. The pre-fix logs and effect counts are retained privately.

Deduplication now compares the primary canonical source ID, verified revision and exact content identity, independently of track, reader/key identity, metadata and comparison roles. UUID spelling is normalized without changing saved provenance. Full plan/snapshot binding remains immutable for each operation. Legacy revisions are unverified for this purpose even when a historical label is supplied: a matching capture with an unknown revision requires reconciliation through its original operation, rather than acquiring another mutation. Different verified forward revisions remain distinct even if their bytes are identical. A conflicting hash for an existing verified source/revision also holds. Existing journal snapshots are validated and consulted, including pre-fix metadata-dependent keys; no destructive reindex or loss of old evidence occurs.

Exact replay may retry **pure preparation only**, before any coordinator native dispatch claim or original gateway operation exists. The journal atomically archives every prior component receipt and binding in checksummed `nexus_preparation_history`, then rebuilds the local preparation projections. This preserves failed/held evidence and recomputes Mastery handoff digests without bypassing source checks or creating a new operation. History is independently validated on retrieval. A restored dependency can then permit the original native grant's first dispatch; concurrent retries retain one effect. Altered inputs cannot enter this recovery path.

If a native claim, UNCERTAIN/VERIFIED gateway operation, or native completion exists, preparation receipts remain frozen. The returned `preparation_retry_policy` explicitly requires retained-hold remediation; it does not grant another dispatch or clear the gap before gateway reservation. Remediation means retain the original operation, source binding, receipt/history digests and failure; register the restored dependency and independent review evidence; reconcile native state read-only through the existing route. Any further mutation requires an applicable separately reviewed recovery/remediation contract. Do not substitute a new operation ID or reset the journal. These boundaries also apply to unrelated historical UNCERTAIN operations.

`completion_scope=PREPARATION_AND_VERIFIED_INGESTION_ONLY` explicitly distinguishes run preparation/ingestion completion from durable Mastery publication, which remains HELD by existing gates. The new regression module is `tests/unit/test_unification_review.py`; its loader selects only the targeted cases, avoiding inflated inherited-test counts. Existing native-authentication, historical retrieval and independent-acceptance limitations remain unchanged.
