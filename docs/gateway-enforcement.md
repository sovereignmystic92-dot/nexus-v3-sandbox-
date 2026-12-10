# NX-FORGE-DISPATCH-CODEX-01: configured worker boundary

Base: PR398 commit d8e85e9daad847bc7d5f95d7cd294a28125979ee.
This candidate hardens that recovered gateway; it is not production activation.

## Mandatory intended configuration

Trusted host startup calls `provision_runtime` once with its resource registry,
authenticated principal reader, provider ports, exact grants and supervised jobs.
It receives a handler accepting ONLY UTF-8 JSON bytes containing `kind` and
`operation_id`. Expose that wire protocol through the existing isolated worker
transport. Do not expose the provisioning factory, callbacks, Python closure,
credentials, database, raw connector RPC or legacy CLI to untrusted worker code.
This patch does not install a transport, process sandbox, credential store or ACL.

The handler cannot accept worker-supplied callbacks, ports, resolver, principal,
worker label, custody epoch, payload, gate or authorization. Those values are
copied at trusted provisioning. Every configured mutation goes through the
original SecureHost and Gateway. Even the internal send port checks the active
UNCERTAIN gateway reservation and exact effect digest before invoking a provider.
Unknown kinds, legacy operation names and direct request overrides fail closed.
Supervised jobs call the actual existing execute_supervised entrypoint; structural
analysis, source checks, append gates and journals remain in force. This
configuration currently authorizes create only; append/update and recovery
operations are not implicitly enabled. DR remains its separate reviewed API.

`provision_runtime` is a TRUSTED host API, not worker-accessible authorization.
Arbitrary Python running in the credentialed host process can inspect closures or
call other APIs: no Python privacy convention prevents that. Actual worker/host
process isolation, provider identity, exclusive credential custody, removal of
alternate write transports and effective grants remain acceptance prerequisites.
The tests verify the serialized interface, not these external controls.

Reattachment verifies retained intent equality and never overwrites authorization,
resets an operation or redispatches an UNCERTAIN operation. A missing journal is
not permission to rebuild old intent. Recovery and independent native readback
remain trusted-host operations under existing authority.

## Mutation entry point inventory and disposition

Scope: repository Python source/tools and workflow definitions at the pinned
base, plus the recovered PR398 package; PR397 is a separately tested preparation
overlay. Static searches/AST inspection enumerate callbacks, transport methods and
HTTP mutation verbs. This is code inventory, not proof of external route exclusion.

| Entry family | Mutation path / bypass of PR398 | Intended configuration |
| --- | --- | --- |
| transcript_supervised_host.execute_supervised, _execute_supervised | caller request -> cortex_create | handler owns GuardedRequest; raw request not exposed |
| transcript_supervised_update._execute_update | caller request -> cortex_update | not provisioned; existing append authority unchanged |
| checkpoint_supervised_host.execute_checkpoint_supervised | request plus write_checkpoint callback | not exposed to worker; separate checkpoint authority required |
| pre_dispatch_recovery.recover_checkpoint_supervised | request plus held-transaction recovery permit | not exposed; existing UNCERTAIN holds preserved |
| connected_supervised_host and supervised/custodied/connected CLIs | host-supplied request pipes into supervised path | old raw RPC transport must not be mounted alongside configured handler |
| transcript_live_handoff, transcript_archived_handoff, transcript_event_execution, transcript_reviewed_execution | notion_write/cortex_write callbacks | legacy lower-level paths excluded from handler |
| nexus_processing_gateway.process, nexus_gateway_runtime.execute, tools/nexus_process.py | four caller-supplied provider ports | not exposed; cannot select via worker request |
| CortexAdapter transport.create/update; bound_cortex_tools | bound transport invokes context_create/context_update | separate legacy transport; excluded from worker credential scope |
| cortex_tools.CortexToolTransport | unbound writes already fail in _write | retain existing denial; do not reactivate |
| cortex_host_bound_handoff, cortex_journaled_handoff, cortex_handoff_orchestrator; Chat handoff/triage | compose adapter/bound transport, no recovered gateway | legacy composition excluded from worker handler |
| notion_checkpoint_api append; tools/notion_archive_live_probe; notion_checkpoint_write_probe and reconcile probe; gemini_notion_fixture_readback | direct Notion PATCH append/readback callbacks | independent authorized probe routes, excluded; no workflow dispatch here |
| versioned_custody_dispatcher Store create/replace; journal custody and recovery_guard file writes | caller storage operations / local journals | trusted storage only, not a worker-selectable action |
| mutation_gateway.Gateway.dispatch, SecureHost.dispatch, old opt-in dispatcher | trusted caller can supply provider/host objects | provisioning-only; worker selects fixed registered operation ID |
| mutation_gateway.RecoveryBatches.stage/dispatch/verify/accept | separate DR state and readback APIs | separate reviewed host control; no generic worker DR kind |
| Memory Forge native harness callbacks from verified review packets | direct pinned MCP/CLI mutation methods | native_send receives validated plan only; actual native launcher pending Atlas |
| Mastery, CSF and Timeline preparation | read-only preparation / held durable learning | assessment kind uses PR397, never mutation/publication |

Hosted Notion probe workflows and external Chat/Atlas connectors are separate
potential write routes; this library cannot revoke their grants. Existing workflow
policy and schedules are unchanged. Do not claim global gateway exclusivity until
the host demonstrates their exclusion for the reserved destination. Raw static
inventory output is retained in private evidence with its digest.

## Exact typed native plans for Atlas

All payloads carry schema `nexus.native-operation.v1`, operation name, ordered
source ID/revision/SHA-256 bindings, and native arguments. The FULL envelope is in
the host intent digest. Dispatch rejects an operation-name mismatch before native
invocation, so checkpoint.create and fact.create cannot substitute under their
shared forge.ingest route. No compatibility fallback accepts old untyped permits.

| Operation | Pinned method / profile | Readback and hold |
| --- | --- | --- |
| checkpoint.create | Gray Matter checkpoint_save, full; agent_id and serialized state | checkpoint_resume plus independent Bolt checkpoint row; not a fact |
| fact.create | Gray Matter memory_add, core; agent_id, subject, text, source, quote | exact native fact ID/content hash and citation; independent Bolt fact row |
| fact.revise | Gray Matter memory_reflect, core; action=update, target_type=id and exact predecessor ID, text/source/quote | at least two source revision bindings; both historical IDs and original citation/source evidence; no text fallback |
| graph.relationship | Gleann inject_knowledge_graph, full; index/nodes/edges | traversal and SQLite edge/source pins; vector result separate |
| index.rebuild | Gleann CLI index build INDEX --docs DOCS --mode docs --no-plugins --host http://127.0.0.1:11434 --quiet | separate destination; exact projected files, passages, dense slots/generation, unchanged graph files |

Gray Matter binary SHA256:
495a85145c8c5fd4b8dcf7a5cbfbe7b5004e60b9f29601aaf023860f6d12ea6d.
Gleann binary SHA256:
02c2d3083466f16a39ef60847e7b4aaa42bf0139cb2870bcf68c45b768f27a19.
These are plans derived from the verified native packets, not engine execution.
Atlas must independently verify binaries, service identity/model and argument
catalog, bind the existing MCP/CLI runner, and verify disposable native outcomes.
The older core-subject memory_add revision path is historical evidence, not an
implicit alternate operation in this candidate. Legacy full-profile revision
UNCERTAIN remains held; do not retry or backfill invented historical citations.

## PR397 compatibility

Optional configured assessment calls prepare_tiered using pinned source bytes,
saved CSF annotations and explicit classification. Missing PR397 fails closed.
Timeline's DateEvidence objects are copied via primitive fields and restored as
the exact immutable type; source/date/span checks remain in the existing adapter.
Undated fiction permits illustrative assessment/candidates but holds Timeline and
durable learning. Dated synthetic documentary comparison prepares Timeline while
durable learning remains held. No automatic publication or claim of novel analysis.

## Evidence and remaining acceptance

Tests use synthetic disposable source/store/ports. Actual execute_supervised runs
under the configured boundary; no test callback is native acceptance. Combined
119-test run includes 11 new boundary tests, 18 DR/integration regressions, 33 PR397
tests and 57 existing supervised regressions. Without PR397, the boundary test
checks missing-dependency failure instead of claiming assessment compatibility.
Dune/Haiti production records were not mutated; fictional and dated synthetic
fixtures verify analogous contract boundaries only, not native fixture acceptance.
Atlas handoff is recorded in Mission Register; acknowledgment/execution are not
assumed. CP02/CP09, live cutover, Haiti durable publication and recovery acceptance
remain held. Independent review and native disposable dispatcher tests are next.
