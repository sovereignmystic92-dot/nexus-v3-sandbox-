# Recovered mutation gateway integration candidate

Assignments: NX-FORGE-DISPATCH-CODEX-01, NX-GATEWAY-FORGE-01,
NX-WORKER-RECEIPT-01 and NX-GATEWAY-DR-01.

The original Cortex Bridge v2 ZIP SHA-256 is
`8ae7ba07f6d6291dee12e05417195ab5afea9693aaacc1c4bd5d6f9ae511637e`.
The recovered Gateway, SecureHost and GuardedRequest are retained with only
package-relative imports changed. Private archives and native receipts are not
part of this patch. The archive has no internal checksum manifest: its external
digest and all twelve ZIP CRC checks were verified, and individual source hashes
were retained in private evidence.

## Entry points

`mutation_gateway.dispatcher.execute_gateway_supervised` invokes the existing
`transcript_supervised_host.execute_supervised` through the original
GuardedRequest. It preserves the complete analysis gate, append restrictions,
source binding and original journal. It denies a caller-supplied request override.
Existing entry points remain available: this opt-in adapter does not establish
host-global removal of alternative connector access. It installs no scheduler,
provider connection, policy exception or authorization.

`dispatch_native` routes checkpoint create and fact create to forge.ingest,
revision to forge.revise, relationship to forge.relationship, and separate index
rebuild to forge.rebuild. Provision exact Resource identities, operation intents,
payloads, principal callback, custody generation and route registry at the trusted
host. The send callback must implement the pinned native method and record native
IDs and source revisions; callback shape alone does not establish native execution.
Checkpoint recovery uses gateway read-only reconciliation, not another dispatch.
Preserve all existing legacy UNCERTAIN operations and original journals. A graph
commit and vector projection failure require separate receipts and must not be
collapsed into a successful index rebuild. No text fallback or legacy retry.

## Disaster recovery

RecoveryBatches uses the SAME gateway database and original SecureHost. Trusted
provisioning must assign its canonical Resource before staging. The configured
registry must explicitly allow recovery.append for that resource namespace.
Intents bind principal, declared worker, destination, generation, batch,
predecessor, cursor, ordered IDs/revisions, count and exact UTF-8 payload SHA-256.
All twelve fields, including archived, remain in raw bytes. Duplicate object keys,
duplicate IDs, conflicting versions and missing fields fail closed.

The local sequence is STAGED -> DISPATCHED -> VERIFIED -> ACCEPTED. Dispatch
exceptions and failed readback enter UNCERTAIN and cannot redispatch. An
interruption before gateway dispatch also holds; destination absence cannot reopen
the operation. Gateway verification and batch verification have a recoverable gap:
fresh exact readback must equal the retained gateway evidence. ACCEPTED inserts
unique source IDs, advances the expected predecessor and stores the binding receipt
in ONE SQLite transaction; repeated acceptance fails without advancement.

Independent readback is a TRUSTED HOST PORT. It must return exact raw bytes,
predecessor, terminal status, attributable operation, canonical target, payload
digest and provider reference. The reference code cannot authenticate a callback
or prove it read an independent provider. Never treat supplied booleans as proof
of remote identity. A fresh journal starts with an empty predecessor; importing an
existing accepted baseline needs separately reviewed bootstrap reconciliation.
This code does not accept or alter the actual B004/B005 checkpoint.

## Acceptance holds

Live execution remains BLOCKED. Notion remote CAS/fencing is not established.
Prove exclusive gateway credential custody, denial of alternate write routes,
authenticated provider principal/effective grants, in-flight writer exclusion,
durable host storage and independent destination readback before any live use.
Local SQLite transactions and declared NX-* labels do not satisfy those controls.
No CP02/CP09 closure, native integration acceptance, Haiti publication or recovery
count advancement follows from the local tests.

Native binaries remain unavailable in this Codex environment. Atlas receipts pin
Gray Matter SHA-256 495a85145c8c5fd4b8dcf7a5cbfbe7b5004e60b9f29601aaf023860f6d12ea6d
and Gleann SHA-256 02c2d3083466f16a39ef60847e7b4aaa42bf0139cb2870bcf68c45b768f27a19.
Actual method/profile binding and native isolated dispatcher tests remain pending.

## Validation

The original reference suite passed 41 tests against both original and packaged
modules. The new tests use disposable synthetic stores/ports only; one invokes
the actual supervised entry point with its existing synthetic source/gate fixture.
Run `PYTHONPATH=src:tests/unit python -m unittest test_mutation_gateway_integration`.
Do not reinterpret synthetic callbacks as native or authenticated provider evidence.
Rollback: remove this opt-in package and its tests; existing paths are unchanged.
