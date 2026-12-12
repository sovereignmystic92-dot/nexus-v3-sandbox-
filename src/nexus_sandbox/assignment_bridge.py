"""Active-host adapter for the existing Mission Register and Gateway.

No executor, provider transport, scheduler, authority issuer or second register.
Construct only in a trusted host; workers must never receive this object/ports.
"""
import hashlib
import json
import re
from .mutation_gateway.gateway import Gateway, digest, transaction

REGISTER = '4058c067-daa4-81b4-a557-d5dcb5e3eb0d'
CLAIM_REPOSITORY = 'sovereignmystic92-dot/nexus-v3-sandbox-'
CLAIM_BRANCH = 'codex/nx-unification-01-20261211'
STATES = {
    'VALIDATED': {'CLAIMED', 'HELD', 'RECOVERY_REQUIRED'},
    'CLAIMED': {'IN_PROGRESS', 'BLOCKED', 'HELD', 'RECOVERY_REQUIRED'},
    'IN_PROGRESS': {'REVIEW_READY', 'BLOCKED', 'HELD', 'RECOVERY_REQUIRED'},
    'BLOCKED': {'IN_PROGRESS', 'HELD', 'RECOVERY_REQUIRED'},
    'HELD': {'IN_PROGRESS', 'RECOVERY_REQUIRED'},
    'RECOVERY_REQUIRED': {'IN_PROGRESS', 'HELD', 'BLOCKED'},
    'REVIEW_READY': {'IN_PROGRESS', 'BLOCKED', 'HELD'},
}
# Progress/questions need durable messages without manufacturing a state change.
STATES = {state: following | {state} for state, following in STATES.items()}


def sections(text):
    """Exact heading/body with one final LF; separator LFs are not content.

    Preserve fetched originals separately. No whitespace/prose/Unicode rewriting.
    Duplicate IDs hold; source prose never becomes executable authority.
    """
    if type(text) is not str or len(text.encode()) > 4 * 1024 * 1024:
        raise PermissionError('Bounded complete register text required')
    headings = list(re.finditer(r'^### (NX-[A-Z0-9-]+)(?=\s|$).*$', text, re.M))
    result = {}
    for h in headings:
        id = h.group(1)
        if id in result:
            raise PermissionError('Duplicate assignment heading')
        following = re.search(r'^### |^</content>', text[h.end():], re.M)
        end = h.end() + following.start() if following else len(text)
        result[id] = text[h.start():end].rstrip('\n') + '\n'
    return result


def discover(text):
    return {id: hashlib.sha256(s.encode('utf-8')).hexdigest()
            for id, s in sections(text).items()}


def envelope(text, id, *, page_revision, approval):
    """approval is a HOST allowlist entry, never parsed from source claims."""
    s = sections(text).get(id)
    if s is None:
        raise PermissionError('Exact registered assignment missing')
    h = hashlib.sha256(s.encode('utf-8')).hexdigest()
    if (type(approval) is not dict or set(approval) != {'id', 'sha256', 'scope', 'reference'}
            or approval['id'] != id or approval['sha256'] != h
            or approval['scope'] != 'offline-engineering' or not approval['reference']
            or type(page_revision) is not str or not page_revision):
        raise PermissionError('Explicit exact-revision host authorization required')
    return dict(schema='nexus.assignment.v1', id=id, register=REGISTER,
                section_sha256=h, revision='sha256:' + h,
                observed_page_revision=page_revision, approval=dict(approval))


def claim_path(id):
    if not re.fullmatch(r'NX-[A-Z0-9-]{1,180}', id):
        raise PermissionError('Stable assignment identity required')
    # One fixed path per assignment, NOT per revision/worker. Never reset/delete.
    return 'assignment-claims/v1/' + hashlib.sha256(id.encode()).hexdigest() + '.json'


class AssignmentBridge:
    """Local recoverable projection; source/register and immutable remote claim win.

    principal() is the existing authenticated host identity resolver. authority
    is an exact allowlist held by that host. Neither port is worker-supplied.
    Any native/engineering mutation still uses its existing dispatcher/gates.
    This adapter never executes source text or independently verifies its author.
    """
    def __init__(self, *, gateway, principal, authority):
        if type(gateway) is not Gateway or not callable(principal) or type(authority) is not dict:
            raise PermissionError('Existing host gateway/principal/authority required')
        self.gateway, self.principal = gateway, principal
        self.authority = json.loads(json.dumps(authority))
        with transaction(gateway.path) as db:
            db.execute('CREATE TABLE IF NOT EXISTS assignment_projection '
                       '(id TEXT PRIMARY KEY, envelope TEXT NOT NULL, worker TEXT NOT NULL, '
                       'principal TEXT NOT NULL, epoch INTEGER NOT NULL, claim TEXT, state TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS assignment_events '
                       '(id TEXT NOT NULL, event TEXT NOT NULL, receipt TEXT NOT NULL, PRIMARY KEY(id,event))')

    def _identity(self):
        value = self.principal()
        if (type(value) is not tuple or len(value) != 2
                or any(type(x) is not str or not x.strip() for x in value)):
            raise PermissionError('Authenticated host principal unavailable')
        return value

    def validate(self, text, id, *, page_revision):
        e = envelope(text, id, page_revision=page_revision, approval=self.authority.get(id))
        worker, principal = self._identity()
        with transaction(self.gateway.path) as db:
            db.execute('BEGIN IMMEDIATE')
            old = db.execute('SELECT envelope,worker,principal FROM assignment_projection WHERE id=?', (id,)).fetchone()
            if old:
                original = json.loads(old[0])
                # Other register appends change page timestamp, not this assignment.
                expected = dict(e, observed_page_revision=original['observed_page_revision'])
                if original != expected or old[1:] != (worker, principal):
                    raise PermissionError('Changed assignment or conflicting worker')
                return original
            target = 'assignment:' + id
            custody = db.execute('SELECT worker,account,epoch FROM custody WHERE target=?', (target,)).fetchone()
            if custody is not None:
                raise PermissionError('Projection missing with retained custody: recovery required')
            # Same existing custody table/transaction; no lease expiry/takeover.
            db.execute('INSERT INTO custody VALUES(?,?,?,?)', (target, worker, principal, 1))
            db.execute('INSERT INTO assignment_projection VALUES(?,?,?,?,?,NULL,?)',
                       (id, json.dumps(e, sort_keys=True), worker, principal, 1, 'VALIDATED'))
        return e

    def _row(self, db, id):
        r = db.execute('SELECT envelope,worker,principal,epoch,claim,state FROM assignment_projection WHERE id=?', (id,)).fetchone()
        if r is None:
            raise PermissionError('Original projection/journal missing; no reconstruction')
        e = json.loads(r[0])
        if (self._identity() != r[1:3] or self.authority.get(id) != e['approval']
                or db.execute('SELECT worker,account,epoch FROM custody WHERE target=?', ('assignment:' + id,)).fetchone() != r[1:4]):
            raise PermissionError('Authority, worker or custody changed')
        return r

    def begin_claim(self, id, *, invocation):
        if type(invocation) is not str or not invocation.strip():
            raise PermissionError('Stable invocation identity required')
        with transaction(self.gateway.path) as db:
            r = self._row(db, id)
        if r[4] is not None or r[5] != 'VALIDATED':
            raise PermissionError('Claim already retained; read-only reconciliation')
        e = json.loads(r[0])
        claim = dict(schema='nexus.assignment.claim.v1', id=id, section_sha256=e['section_sha256'],
                     approval_reference=e['approval']['reference'], scope='offline-engineering',
                     worker=r[1], principal=r[2], epoch=r[3], invocation=invocation,
                     path=claim_path(id), revision=e['revision'],
                     repository=CLAIM_REPOSITORY, branch=CLAIM_BRANCH)
        # Reserve existing Gateway intent BEFORE returning a host tool-call plan.
        # This is not the provider mutation. Only the reserving invocation may
        # send one GitHub create-new-file; any later call reconciles read-only.
        return self.gateway.dispatch(op='claim:' + id, target='assignment:' + id,
            worker=r[1], account=r[2], epoch=r[3], route='orchestrator.create',
            payload=claim, expected_digest=digest(claim), provider=lambda p:p)

    def claim_observed(self, id, *, claim, commit, readback):
        """HOST-only exact immutable GitHub readback after definitive create or recovery.

        readback(op,target) must provide original attributable terminal evidence
        from the authenticated connector, never worker assertions. Absence or
        uncertain acknowledgment does NOT authorize another create.
        """
        with transaction(self.gateway.path) as db:
            r = self._row(db, id)
        e = json.loads(r[0])
        if (type(claim) is not dict or claim.get('id') != id or claim.get('section_sha256') != e['section_sha256']
                or claim.get('path') != claim_path(id) or claim.get('worker') != r[1]
                or claim.get('principal') != r[2] or claim.get('epoch') != r[3]
                or not re.fullmatch('[0-9a-f]{40}', commit)):
            raise PermissionError('Remote claim binding mismatch')
        op = 'claim:' + id
        if self.gateway.state(op) == ('UNCERTAIN',):
            self.gateway.reconcile(op=op, target='assignment:' + id, worker=r[1],
                account=r[2], epoch=r[3], route='orchestrator.create', expected_digest=digest(claim), observe=readback)
        elif self.gateway.state(op) != ('VERIFIED',):
            raise PermissionError('Original claim intent missing')
        evidence = readback(op, 'assignment:' + id)
        with transaction(self.gateway.path) as db:
            db.execute('BEGIN IMMEDIATE')
            r = self._row(db, id)
            saved = db.execute('SELECT receipt FROM evidence WHERE op=?', (op,)).fetchone()
            if (saved is None or json.loads(saved[0]) != evidence or evidence.get('provider_ref') != commit
                    or evidence.get('operation') != op or evidence.get('target') != 'assignment:' + id
                    or evidence.get('digest') != digest(claim) or evidence.get('terminal') is not True
                    or evidence.get('attributed') is not True):
                raise PermissionError('Fresh exact claim readback required')
            doc = json.dumps(dict(claim=claim, commit=commit), sort_keys=True)
            if r[4] is not None and r[4] != doc:
                raise PermissionError('Retained claim conflict')
            db.execute('UPDATE assignment_projection SET claim=?,state=? WHERE id=?',
                       (doc, 'CLAIMED' if r[4] is None else r[5], id))
        return self.retrieve(id)

    def event(self, id, *, event_id, expected_state, state, body, current_section_sha256, current_claim):
        """HOST-only progress/questions/results. No dispatcher/effect invocation.

        current_claim is authenticated fresh readback of the immutable claim
        document, not a worker-supplied wire parameter. VERIFIED is deliberately
        unavailable here: independent review must be recorded by its own actor.
        """
        if (state not in STATES or type(body) is not dict or type(event_id) is not str or not event_id):
            raise PermissionError('Invalid author transition; VERIFIED requires independent review')
        with transaction(self.gateway.path) as db:
            db.execute('BEGIN IMMEDIATE')
            r = self._row(db, id)
            e = json.loads(r[0])
            if current_section_sha256 != e['section_sha256'] or r[4] is None or json.loads(r[4]) != current_claim:
                raise PermissionError('Current source/remote claim differs; hold')
            payload = dict(id=id, event=event_id, expected=expected_state, state=state, body=body,
                           section_sha256=e['section_sha256'], claim_commit=current_claim['commit'],
                           worker=r[1], principal=r[2], epoch=r[3])
            receipt = dict(payload, sha256=digest(payload))
            old = db.execute('SELECT receipt FROM assignment_events WHERE id=? AND event=?', (id,event_id)).fetchone()
            if old:
                if json.loads(old[0]) != receipt:raise PermissionError('Conflicting replay')
                return receipt
            if r[5] != expected_state or state not in STATES.get(r[5], set()):
                raise PermissionError('Stale/illegal transition')
            db.execute('INSERT INTO assignment_events VALUES(?,?,?)', (id,event_id,json.dumps(receipt,sort_keys=True)))
            db.execute('UPDATE assignment_projection SET state=? WHERE id=?', (state,id))
        return receipt

    def retrieve(self, id):
        with transaction(self.gateway.path) as db:
            r = self._row(db, id)
            events = [json.loads(x[0]) for x in db.execute('SELECT receipt FROM assignment_events WHERE id=? ORDER BY rowid', (id,))]
        state = 'CLAIMED' if r[4] else 'VALIDATED'
        try:
            for event in events:
                payload = dict(event);h = payload.pop('sha256')
                if (digest(payload) != h or event['id'] != id or event['expected'] != state
                        or event['state'] not in STATES.get(state,set())):
                    raise PermissionError('Corrupt retained event chain')
                state = event['state']
        except (KeyError, TypeError, ValueError):
            raise PermissionError('Corrupt retained event chain') from None
        if state != r[5]:raise PermissionError('Retained projection/event mismatch')
        return dict(envelope=json.loads(r[0]), state=state,
                    claim=None if r[4] is None else json.loads(r[4]), events=events,
                    execution_authorized_by_mailbox=False, independently_verified=False)
