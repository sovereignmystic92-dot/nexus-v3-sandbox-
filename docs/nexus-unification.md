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

## NX-MASTERY-RESTORE-READER-01 and native provider binding

This continuation extends the same PR401 branch from `e6efbd5ba93f2a577053f2d8428f01b0e765e464`; it creates no competing engine, import, branch or schedule. The missing engineering contracts were: native dispatch had an opaque `native_send` callback with no structured effective-grant/catalog binding; historical retrieval required an unavailable native exact-version capability; restored-corpus traversal had no manifest-bound Mastery query selector. Actual provider authority, existing verification material, advertised transport and independent custody are external prerequisites, not engineering credentials to manufacture.

### Authorized native host

Provision `native_provider=NativeProviderBinding(...)` on the existing runtime. It retains its intent in the **same gateway journal**, and requires distinct authenticated `native_catalog`, `native_authority` and `native_operation_readback` readers plus an existing host `invoke(service, plan, context)` port. The fixed service, pinned Gray Matter/Gleann engine, advertised method/profile/transport, actual principal, declared worker, target, custody epoch, route, payload hash, complete source pins and readback identity are bound together. Authority must attest the exact binding, allowed state, effective principal and grant reference. The wrapper never issues a grant, authenticates a new account or installs credentials. Reader IDs and MACs do not independently prove service permissions or key custody.

The runtime passes the exact original reservation context to the host binding; it cannot be supplied by worker wire requests. The provider intent commits before invocation. A retained intent cannot invoke again, even when a reply is lost. Independent readback must match original authorization, source/destination/payload binding, terminal attribution and provider reference. Revoked/changed authority and stale custody deny readback, including reads of retained unified completions. Unknown outcomes remain under the original gateway's read-only reconciliation, never a reset or resend. Graph and vector operations retain their distinct plans/outcomes. Old opaque callbacks remain compatibility fixtures and do not constitute authenticated native acceptance.

Atlas's next executable native setup: bind the existing permitted transport and effective-grant reader to this contract in the already assigned disposable namespace, using the preserved Dune and labeled legacy-Haiti inputs. If the exact grant/principal/reader or method is unavailable, report that operation as held and do not synthesize a signature or substitute a fixture identity. Athena must re-review this exact continuation and verify real provider/custody receipts before native acceptance. The original Haiti publication and CP02/CP09 restrictions are unchanged.

### Explicit composed exact-version read

`ExactVersionBinding` is an optional, explicitly provisioned host binding on `ProvenanceAdapter`; defaults still abstain and never fall back. It composes an advertised **exact-ID** native read with an independent retained-version lineage reader and an effective read-authority reader. This is not a newly invented native historical API, ordinary semantic search or raw-storage shortcut. The catalog must actually advertise the exact-ID method; the executing principal must already have permission. The existing Gray Matter exact-ID operation is the only pinned method family supported here. Host readers normalize returned data while preserving exact body/citation/version identities; no automatic parser for an undisclosed provider response or endpoint is invented.

Ports: `native_catalog`, `native_exact_id`, `retained_lineage`, `historical_authority`. A lookup binds native ID, native version token and UTF-8 content SHA-256; it verifies exact current/retired state, successor and citation against independently retained lineage. A source revision is accepted only with retained source ID/digest and independent revision evidence reference. Missing creation-time provenance returns `ABSTAIN_HISTORICAL_REVISION_UNKNOWN`, even if native body/version can be read. Haiti remains unknown; identical archive bytes or later revisions never backfill creation provenance. Positive synthetic tests cover current and retired records and fresh-process consistency; real authorized host lookup remains Atlas's acceptance work. The original unadvertised protected-native capability is not reported as installed or exercised.

### Cortex-independent restored Mastery query

`RestoredMasteryReader` extends the existing `knowledge_mastery_exchange` module, reusing claim/exchange preparation. No importer, write port, vector index, inference model or replacement memory engine is added. Provision it as `restored_reader` plus immutable `restored_jobs` on `provision_runtime`. Worker selector: `{"kind":"mastery_query","operation_id":"registered-query"}`. Workers cannot supply queries, manifests, readers, grants or source pins. Cortex ports may be `None`; they become fail-closed disabled transports. Publication guards are unchanged.

The reader accepts the exact original payload bytes and a hash-pinned **descriptor** of the frozen manifest. Descriptor schema:

```json
{"schema":"nexus.restored-corpus.v1","payloads":[{"key":"original-file-key","sha256":"external-payload-hash","scope":"frozen_v89"}],"root":{"id":"source-root-id","version":89},"record_count":146,"dependency_count":334,"parent_count":21}
```

Preserve original filenames or provide an explicit mapping. The descriptor's compact sorted-key UTF-8 JSON digest is pinned separately from original payload/ZIP hashes; it is not a replacement claim about the portable package bytes. Each original payload SHA-256, all twelve record fields, unique identity/name, revision, ordered dependency multiplicity, parents, closure and cycles are checked. `supplemental_current` is distinct from `frozen_v89`; current supplemental records do not certify historical v89 custody.

Authenticated ports: `restored_query`, `restored_record`, `restored_authority`, with existing executing-principal callback, exact restored namespace/engine and a pinned `model_identity`. A missing model identity holds even when reader ports exist; do not invent an embedding model or vector rank. Query requests contain the unchanged question, original cutoff, engine and manifest binding; **no expected answer IDs**. Native query order, distinct source/revision pairs, positive vector evidence and original cutoff are enforced. Host normalization must preserve actual native ranking and exact spans; it must not invent vector ranks or silently turn lexical results into semantic evidence. Native exact record readback must match the entire frozen twelve-field envelope. Dependencies and parents are independently reread under the applicable per-record grants; ordinal duplicates are retained.

The returned Mastery evidence receipt contains exact source-attributed excerpts, record/native IDs, record versions, byte spans/digests, frozen/supplemental scope, dependency/parent evidence and existing claim/exchange candidates. It labels the answer as **source extracts, not new synthesis or empirical corroboration**. Historical archive revision remains explicitly unknown unless independently supplied through its separate provenance path. Empty native results abstain; missing authenticated ports hold. No import, publication or durable-learning gate is satisfied by this read operation.

Atlas: run unchanged registered R1–R7 through this exact selector with the preserved frozen queries and original top-8 Gray Matter/top-5 Gleann settings. Supply the already restored namespace and existing authorized native query/record/authority ports; do not reimport or retune. Compare required sources only after retrieval. Record ranking/answer fidelity separately, exact citations, engine/model identity, manifest digest, native response digests and same-route process restart/replay. Athena independently checks these receipts. Missing ports in Daedalus's environment produced seven explicit holds, **zero native queries** and zero Cortex calls; they are not R1–R7 retrieval passes.

### Evidence and remaining boundaries

The current private diagnostic reconstructed sixteen canonical payloads from nineteen existing Notion pages and matched every original manifest hash: 146 records, 334 dependency references, 21 parents, Mastery v89. Both fresh-process R1–R7 entrypoint diagnostics returned the same held receipt digest. This establishes preservation and fail-closed routing only. It does not reproduce Atlas's native restore, prove possession of the portable ZIP, demonstrate semantic parity or exercise a native historical endpoint.

Targeted synthetic tests cover grant denial/revocation, method absence, stale/conflicting custody, wrong readback, durable provider intent and post-effect process death/recovery, exact current/retired citations, wrong-version/citation substitutions, unknown historical revision, all-field manifest matching, dependency multiplicity, caller injection and fresh-process replay. Native service readers and grant/custody assertions must still be independently verified in Atlas's lane; no production or shared-source mutations are performed by these tests. Reproduction commands and actual counts are retained in the PR/Mission Register receipts.


## NX-CP09-CUSTODY-RACE-01: provider dispatch and readback

At reviewed head `49a73f89e82ed10ddc09966133332280d1ed62ad`, a
supported `Gateway.assign` cannot transfer a target after provider intent commit
and before invocation: the original gateway reservation remains UNCERTAIN, and
assignment rejects any UNCERTAIN operation on that target. The deterministic
post-commit callback test confirms rejection before any effect, followed by one
effect by the unchanged incumbent. Lost acknowledgments and interruption keep
this reservation; they never authorize takeover or a second send. No send-race
reproduction through this supported custody interface was obtained.

The equivalent readback gap **was reproduced**: a verified operation allows a
legitimate assignment during reader I/O, and the old implementation returned
stale-custody evidence. `NativeProviderBinding.observe` now linearizes readback
at a final journal transaction: custody must still match the original epoch,
the exact operation binding must remain UNCERTAIN or VERIFIED, and the retained
provider intent must be unchanged. Concurrent exact reconciliation from
UNCERTAIN to VERIFIED remains valid. Reader I/O holds no journal lock, and no
provider callback, resend, intent erasure or recovery-state reset is introduced.
A later transfer does not retroactively invalidate an observation; downstream
mutations must continue to validate their own custody/reservation atomically.

Reproduce synthetic tests with:

```sh
PYTHONPATH=src:tests/unit python -m unittest -v test_native_custody_race test_native_restore_bindings
PYTHONPATH=src python tools/validate.py --output /tmp/nexus-custody-validation.json
```

The nine new cases include the forced send/readback interleavings, runtime
completion readback, stale incumbent send, lost acknowledgment/restart replay,
concurrent exact reconciliation and two explicit local-corruption injections.
The latter injections are outside supported APIs; they are not demonstrated
worker privileges. Existing process-death tests remain part of the native-host
regression suite. Test ports, identities, grants and effects are synthetic.

The journal is a trusted host boundary, not remote provider fencing. There is
no demonstrated provider-side epoch enforcement or exclusive production
credential custody. Direct database writers, an alternate journal or unguarded
provider route invalidate the assignment guarantee; fabricated terminal
readback is not legitimate reconciliation. Native acceptance remains held
until Atlas demonstrates actual exclusive custody, terminal attribution and
provider isolation in its existing disposable scope, and Athena independently
verifies the exact revision. CP02/CP09, legacy UNCERTAIN operations, graph/vector
separation, Haiti publication holds and Cortex operation remain unchanged.

## R003: advisory claim reconciliation preparation

`knowledge_mastery_claims.prepare_reconciliation` reuses existing
`VerifiedSource` and authenticated `EvidenceReader` contracts. It is a trusted
host preparation function, not an exposed worker selector, native endpoint,
writer, replacement engine or automatic Meditate hook. Actual dispatcher/native
integration and independent acceptance remain pending.

Inputs bind stable claim identity, exact source/revision/digest, UTF-8 passage
span/digest, host-provided normalized proposition, polarity, scope/time,
epistemic class, pending review state and authority scope. The host supplies its
existing executing principal and authenticated reconciliation_authority and
reconciliation_lineage readers. Those roles are contracts for already authorized
host receipts, not invented provider APIs or installed credentials. Each grant
binds caller, exact claim hash and source pins; authorization precedes content
and lineage processing. Denied evidence emits no count or relationship and is
not sent to the lineage reader. Pair receipts project only the two authorized
family witnesses; unrelated family IDs in internal witnesses never leak.

Known common family yields SAME_FAMILY without independent support. Supporting
propositions require exact normalized proposition, scope/time, documentary
empirical class and reciprocal verified independent-family witnesses to stage
INDEPENDENT_SUPPORT. Known-lineage opposing scoped propositions yield only
POTENTIAL_CONFLICT. Common-family disagreement retains both SAME_FAMILY and a
separate potential conflict, preserving both citations. Unknown lineage,
missing historical revision, differing scopes/time or epistemic classes remain
UNRESOLVED. No semantic matcher or automatic truth/confidence decision exists.
An absent historical revision stays None; it is never inferred or backfilled.

Outputs retain both claims, passage quotes and source evidence references,
canonical deterministic relation IDs, caller/reader bindings and explicit
advisory status. Ordering/replay and fresh-process reproduction are stable.
No source merging, deletion, revision, confidence changes, publication or
provider writes occur. Any future authorized persistence must use existing
Gateway operation identity, custody and uncertain-outcome reconciliation.

```sh
PYTHONPATH=src:tests/unit python -m unittest -v test_claim_reconciliation
```

Sixteen disposable synthetic cases cover the bounded C02/C03/C04 advisory
controls and negatives, unchanged source/citation history, restricted evidence
and family metadata, missing authenticated ports, unknown revision and
fresh-process replay. These do not constitute twelve-case formal R003 or native
acceptance. Restricted-dependency integration, correction/current selection,
full persisted relation recovery and actual native authority remain for the
existing independent review and host integration workflow.
