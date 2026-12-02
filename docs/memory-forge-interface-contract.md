# Proposed unified memory interface — acceptance contract
Status: design only; no runtime implementation or authority expansion.
Parent: docs/memory-forge-cortex-parity.md.
| Operation | Acceptance evidence |
|---|---|
| search | Ranked native and semantic hits, stable IDs, text binding, checkpoint digest, confidence and explicit missing results |
| fetch | Exact ID and revision, text digest, source pointer, no silent substitution |
| recall | Evidence-bound synthesis, current and superseded claims, uncertainty, no unsupported causal links |
| write | Existing Rule 16/17 authorization, immutable intent, idempotency, quality gate and verified readback |
| write_status | Distinguish prepared, dispatched, unknown, verified and rejected; never retry unknown outcome automatically |
| conflicts | Typed claim pairs with temporal scope, evidence and unresolved/resolved status; preserve both versions |
| forget | Explicit authorized target, confirmation, defined retention and deletion scope, verify absence; no destructive action in this pilot |
## Cross-cutting tests
Reject wrong revision, altered text digest, unsupported confidence promotion, duplicate mutation, missing source and unauthorized mutation. Separate original source passages from derived memory facts. Keep provider-specific algorithms behind adapters. Do not expose credentials or raw private logs.
## Current dependency
Evidence export run 46898185439 must pass and its artifact must be independently checked before claiming exact payload handoff. Full transcript loop and independent semantic acceptance remain open. No new runtime work or production merge authorized by this document.
