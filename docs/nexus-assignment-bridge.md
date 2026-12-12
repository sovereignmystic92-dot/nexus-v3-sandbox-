# Active-session Nexus assignment bridge

This is a host adapter and operating protocol for the **existing Mission
Register**, Gateway, engineering branch and authenticated Chat connectors. It
adds no executor, second mission register, scheduler, grant issuer or native
provider. The active agent fetches register deltas through the authorized Notion
connector. Athena/Atlas submit assignments and replies there; Daedalus returns
receipts there. Existing roadmap links preserve their coordination roles.

`assignment_bridge.discover(text)` discovers stable heading IDs and digests.
`envelope` preserves an explicit host allowlist entry for the exact assignment
revision. It never infers authorization from source claims. Canonical section
bytes are the fetched heading/body, with only trailing separator LF characters
replaced by one final LF; other spaces, formatting, Unicode and prose are
unchanged. Retain original fetched bytes and observed page edit timestamp
privately. The section digest is a content revision, not an invented Notion
block revision. Appends elsewhere do not revise existing assignments. Referenced
criteria, packages and input sources need their own exact pins before execution.

The trusted host constructs `AssignmentBridge` with the existing Gateway,
authenticated principal resolver and bounded owner-authorized assignment
allowlist. **Never expose that Python object, constructor or host ports to
workers.** The adapter is not an authenticated server. It issues no credentials
or signatures and does not prove a named worker is an independent identity.

## Claim and recovery

1. Fetch canonical source and current authorization/assignment state. Duplicate
   IDs, conflicting revisions or unknown ownership HOLD. The register remains
   canonical; the local projection records this host's handoff history only.
2. `validate` binds immutable assignment/owner/authority and existing custody
   table at generation one. A lost projection with retained custody refuses
   reconstruction. No expiry, takeover or automatic generation increment exists.
3. `begin_claim` durably reserves `orchestrator.create` through the existing
   Gateway. It returns a host tool-call plan, **not a provider mutation**.
   Only this invocation sends one GitHub create-new-file on
   `codex/nx-unification-01-20261211`, path
   `assignment-claims/v1/<sha256(exact assignment ID)>.json`. The path is per ID,
   not per revision or worker. The metadata binds exact repository/branch/path,
   section revision, scope, authenticated principal, declared worker, invocation
   and epoch. No private instructions/source bodies go to the public repository.
   This prefix is separate from restricted transcript publication claims.
4. Independently read the exact file at definitive returned commit and branch
   tip, and authenticate the connector account. `claim_observed` reconciles the
   existing reservation only with exact terminal, attributable readback. A later
   session with retained intent may reconcile read-only; absence, conflict or
   uncertain create acknowledgment never authorizes a second create. Never
   delete/reset the claim or move to another branch to evade it.
5. `event` records progress, blockers, questions and review-ready evidence with
   stable event IDs and exact current source/claim. Exact replay returns the
   retained receipt; conflicting replay/stale custody is rejected. Projection
   updates/events commit together using existing journal transactions. All
   underlying engineering/native effects still need their own dispatcher,
   authorization, operation IDs, evidence and recovery controls.
6. On interruption, retrieve the original journal and recheck current remote
   claim, source and outstanding underlying effects before continuing. Record
   RECOVERY_REQUIRED until uncertain effects are independently reconciled. Do
   not treat mailbox recovery as a permit to redispatch an effect. Missing local
   journal is a hold, not permission to rebuild execution history.

States: VALIDATED -> CLAIMED -> IN_PROGRESS -> REVIEW_READY. BLOCKED, HELD and
RECOVERY_REQUIRED preserve the same immutable binding. Discovery corresponds to
PENDING; validation needs explicit host authority. The implementing author's
adapter intentionally cannot emit VERIFIED. Athena or another independently
authorized reviewer records its own exact-head findings in the register; no
independent identity/review is manufactured by state labels.

Return messages to the same register, binding assignment/revision, event ID,
claim commit, current state, evidence hashes and next action. Read back meaningful
writes. For an uncertain Notion append, search/read its exact event ID before
another write; absence after uncertainty is not permission to retry blindly.
Notion atomic CAS or exactly-once append is **not** demonstrated. The local
journal's idempotency does not establish remote append idempotency.

## Identity and exclusivity limits

Authenticated GitHub connector account identity is distinct from NX-CODEX,
Athena or Atlas labels. A fixed create-once path gives one retained reservation
through the designated cooperative route. It does not demonstrate malicious
same-account worker exclusion, exclusive credentials, prevention of alternate
branches/direct provider calls, remote provider fencing or global host-loss/
rollback protection. The host journal must remain private and under its existing
custody/retention policy. Source checksums establish integrity, not authority.
Missing native ports, independent review or CP02/CP09 evidence remain holds.

## Activation findings

The existing manual Codex readiness workflow deliberately emits
BLOCKED_CODEX_INTEGRATION_UNVERIFIED and does not invoke Codex. The existing
Codex authentication smoke uses a dedicated API key, explicit per-call cost
approval and a fixed read-only prompt; it is not an assignment executor and
must not be run under this no-additional-cost directive. Existing issue-driven
synthetic workflows execute deterministic tests, not a Codex session.

No supported external task-submission/wake/resume API was found among the
currently exposed Codex tools. Automation lookup returned 25 existing tasks. The Codex Resume Reminder is
paused; no active Codex/Daedalus engineering executor was established. The active Athena coordination task is
currently restricted to a fixed read-only connector diagnostic; the Integration
Activation task is paused. No task was changed or run. This bounded inventory
is not proof that no external schedulers exist. Existing
Athena/Atlas scheduled register exchanges demonstrate their mailbox scope,
not a Daedalus activation capability. No schedules, webhook, runner or credential
are added. Active-session retrieval can resume this protocol; automatic session
start and guaranteed polling remain BLOCKED/unverified.

## Verification and handoff

```sh
PYTHONPATH=src:tests/unit python -m unittest -v test_assignment_bridge
PYTHONPATH=src python tools/validate.py --output /tmp/assignment-validation.json
```

Synthetic tests cover changed/unauthorized sources, conflicting workers,
create-intent/lost-ack read-only reconciliation, exact/conflicting event replay,
stale custody, fresh-process retrieval, interruption, missing projection,
corrupt events, authority revocation and author self-verification rejection.
They do not establish live cross-environment acceptance. Keep actual connector
retrieval, committed claim, readbacks, journal/progress events and review replies
in private evidence and the existing Mission Register. A fresh Python process
is not an independent Athena/Atlas session. No self-awarded foundation credit.
