# NX-PROVENANCE-ADAPTER-ACCEPTANCE-01

Baselines: PR399 f58c7119aa8caefb71781d075cb471d7676b34b4 and PR397
718e92c02fd7d4109106156ea03fc3362be7cad0. This combined review candidate reuses
the five PR397 files unchanged; it does not implement another knowledge engine.
No merge or production activation is implied by preparing the candidate.

## Trusted host contract

`ProvenanceAdapter` receives only authenticated, independently scoped READ ports:

- read_native(native_id): normalized exact ID and original content string.
- resolve_provenance(native_id, native_content_sha256): independently retrieved
  retained binding with native_id, native_sha256, source_id, source_revision,
  archive_sha256 and evidence_ref. Do not derive this witness from worker text.
- read_archive(source_id, exact_revision): normalized source_id/revision, exact
  UTF-8 raw bytes and canonical URL. No current-revision substitution.
- Optional recover_revision(native_id, native_sha256, source_id): independently
  retrieved contemporaneous revision witnesses. The bounded contract currently
  accepts exactly one matching witness with a distinct evidence reference and kind
  contemporaneous_revision_binding. Missing, conflicting or unavailable evidence
  holds. Never infer the revision from today's archive, mutate historical native
  metadata or create a retrospective citation. Resolution is recorded separately.
- Optional read_historical(native_id, native_version_hash): protected exact-version
  citation/record lookup, not ordinary current search. Native version tokens and
  plain UTF-8 content SHA256 are distinct fields. Return normalized original ID,
  content, native_version_hash, retired/current state, replaced_by and citation_ref.
  None means confirmed unavailable for that exact version. Denial, timeout or
  uncertain absence must raise; errors hold and never become current-search fallback.

These are normalization contracts, not invented provider APIs. Atlas must bind
them to its already authorized native methods and independent archive readers.
The adapter cannot prove a callback's authentication or independence. Existing
worker/host isolation and effective grants remain prerequisites; no new credential
or grant is created by a matching record, label or evidence_ref.

The configured runtime owns `provenance_jobs` and `historical_jobs`. Workers can
select only a preauthorized operation ID; they cannot pass source bindings,
claims, archive bytes, provenance readers or replacement metadata. Unbound legacy
`assessments` configuration now fails closed. Adapter and gateway share the same
trusted journal path. Native, historical and assessment job IDs cannot collide.
This is enforcement at the existing worker wire interface, not a sandbox against
arbitrary hostile Python running inside the trusted host process.

## Source roles and exact bytes

A host job declares exactly primary, or primary plus comparison_left and
comparison_right. Each role appears once. Expected source ID/revision/SHA256 and
classification set must equal the set actually verified; unrelated, missing or
duplicate source specifications hold. Multiple roles may legitimately refer to
one source (e.g. two events in the same transcript), but identical comparison
events are rejected. The primary transcript need not be a comparison endpoint.
CSF and tiered assessment consume only the independently verified primary bytes;
Timeline consumes only the two explicitly bound endpoint sources. Both retain
native ID/content digest, source revision/archive digest and evidence reference.

Dates accept only a complete explicit English `D Month YYYY` literal. Calendar
validation produces ISO YYYY-MM-DD and retains the original literal, UTF-8 byte
span, span digest and complete source digest. Slash dates, ambiguous ordering,
abbreviations, invalid calendars and partial tokens fail. The host selects the
reported adoption-date span from reviewed context: valid syntax does not prove
the event's truth or establish that any nearby date is an adoption event. No
source text is normalized or rewritten. All comparisons are chronology_only;
effectiveness and causality are NOT_ESTABLISHED. Undated/fictional and publication
holds remain. Verified bytes do not establish full original transcript fidelity.

## Journal and protected citation route

Assessments persist exact verified input snapshots as VERIFIED_INPUTS in the
existing host journal before preparation. Fresh resume rereads evidence and
requires the identical input digest; changed bytes/annotations cannot rebind an
operation. Completion stores a deterministic, digest-protected receipt with
independent local readback. An interrupted process cannot publish or duplicate a
native effect: no provider writer exists, durable learning is always HELD, and
exact completed replay returns the same receipt. This is not permission to reset
lost transcript/native mutation journals or resume held provider mutations.

The historical_citation worker kind is separate from assessment and current
search. Only host-pinned IDs, plain body hashes and native version hashes are
queried. Retired records must link to the exact next native ID and terminate in
the expected current record. Missing historical citations return explicit
UNAVAILABLE without inventing provenance or silently querying a newer version.
Authorized replies include exact verified body text and citation references;
keep them private. Historical lookup performs no source/provider mutation and
does not change the provenance assessment table.

## Fourteen registered acceptance criteria

All listed tests are offline synthetic contract evidence, not native acceptance.
Run `PYTHONPATH=src:tests/unit:tests python -m unittest test_provenance_acceptance -v`.

| Criterion | Test / result covered |
| --- | --- |
| A1 | Valid exact native-to-archive binding and independent primary/endpoint roles |
| A2 | Wrong returned native ID held |
| A3 | Changed native content digest held |
| A4 | Changed archive bytes held |
| A5 | Wrong/missing revision held; exact independent contemporaneous witness resolves only the derived binding, original metadata unchanged |
| A6 | Worker forged provenance, revision, claims, bytes and reader overrides denied before evidence access |
| A7 | Unrelated, duplicate or missing role/source specifications rejected |
| A8 | 2 October 2023 -> 2023-10-02; 30 September 2025 -> 2025-09-30; source bytes unchanged |
| A9 | Ambiguous, invalid and partial date literals rejected |
| A10 | Synthetic Dune-like undated fiction remains illustrative; Timeline/durable learning held |
| A11 | Synthetic Haiti-like adoption chronology is before/chronology_only; causal promotion and publication held |
| A12 | Deterministic exact replay with one local receipt and zero provider writes |
| A13 | Real child-process exit after VERIFIED_INPUTS; fresh resume verifies inputs and completes once |
| A14 | Separate configured protected lookup returns exact retired/current lineage and content, or explicit unavailable; no current-search fallback |

Actual verified Dune/Haiti source packets and native engines remain Atlas's
disposable acceptance work. Synthetic test names do not establish that those
originals were retrieved or processed in this run. Chat must independently verify
exact code/receipts. Register coordination, request acknowledgment and await actual
evidence; no automatic communication or acceptance is assumed.

CP02/CP09, Haiti durable publication, real recovery counts and production holds are
unchanged. No merges, cutover, source mutation, new grants, paid service or schedule
change. Reuse existing custody and exact-ID readback; preserve legacy UNCERTAIN.
