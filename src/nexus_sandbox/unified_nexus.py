"""Durable coordination of existing adapters; no new engine or write authority.

Trusted configured_runtime constructs this coordinator. Expose only its serialized
selectors through the existing isolated worker transport. SQLite is the existing
host journal, not a substitute for native Memory Forge or archival custody.
"""
import json
from hashlib import sha256
from .provenance_adapter import canonical,checksum,ProvenanceHeld,VerifiedSource,evidence_read,ProvenanceAdapter
from .evidence_reader import require_reader
from .mutation_gateway.gateway import transaction
from .combined_knowledge import prepare_tiered
from .csf_source_intake import prepare_source,prepare_findings
from .provenance_timeline import compare_source_roles

COMPONENTS=('source','memory_forge','csf','timeline','mastery')
STATES=('HELD','FAILED','COMPLETED','NOT_APPLICABLE')

class UnifiedNexus:
    def __init__(self,*,gateway,jobs,provenance,legacy_reader,native_step):
        self.gateway=gateway;self.path=gateway.path
        self.jobs=json.loads(canonical(jobs));self.provenance=provenance
        self.legacy_reader=legacy_reader;self.native_step=native_step
        for op,job in self.jobs.items():
            if (not op or set(job)!={'track','source','native_operation','claims','comparison'}
                    or job['track'] not in ('legacy','forward')
                    or type(job['claims']) is not dict):raise PermissionError('Exact host unified job required')
            if job['track']=='forward' and (type(provenance) is not ProvenanceAdapter or provenance.path!=self.path):
                raise PermissionError('Same-journal verified provenance adapter required')
        with transaction(self.path) as db:
            db.execute('CREATE TABLE IF NOT EXISTS nexus_preparation_history (operation TEXT, attempt INTEGER, evidence TEXT NOT NULL, PRIMARY KEY(operation,attempt))')
            db.execute('CREATE TABLE IF NOT EXISTS nexus_source_holds (operation TEXT PRIMARY KEY, plan TEXT NOT NULL, receipt TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS nexus_runs (operation TEXT PRIMARY KEY, plan TEXT NOT NULL, snapshot TEXT NOT NULL, binding TEXT NOT NULL UNIQUE)')
            db.execute('CREATE TABLE IF NOT EXISTS nexus_ingestions (source_key TEXT PRIMARY KEY, operation TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS nexus_components (operation TEXT, component TEXT, receipt TEXT NOT NULL, PRIMARY KEY(operation,component))')

    def _sources(self,job):
        if job['track']=='forward':
            source_job=dict(job['source'],claims=job['claims'],comparison=job['comparison'])
            _,sources,roles=self.provenance.verify_inputs(source_job)
            return sources,roles,[]
        identity=require_reader(self.legacy_reader,'legacy_record')
        spec=job['source']
        if (set(spec)!={'native_id','content_sha256','source_id','source_class','historical_revision','limitations'}
                or spec['source_class'] not in ('documentary_source','fiction_commentary')
                or type(spec['limitations']) is not list or not spec['source_id'] or not spec['native_id']):
            raise ProvenanceHeld('Exact available legacy identity and limitations required')
        record=evidence_read(self.legacy_reader,spec['native_id'])
        if (type(record) is not dict or record.get('id')!=spec['native_id']
                or type(record.get('content')) is not str
                or sha256(record['content'].encode()).hexdigest()!=spec['content_sha256']):
            raise ProvenanceHeld('Legacy available bytes mismatch')
        # This token denotes ONLY the current captured bytes, NEVER a recovered
        # historical source revision. Preserve original metadata independently.
        limitations=list(spec['limitations'])
        if not spec['historical_revision']:limitations.append('HISTORICAL_REVISION_UNVERIFIED')
        if not record.get('url'):limitations.append('SOURCE_URL_UNAVAILABLE')
        limitations.append('AVAILABLE_CAPTURE_NOT_HISTORICAL_ARCHIVE_CERTIFICATION')
        source=VerifiedSource(spec['native_id'],spec['content_sha256'],spec['source_id'],
            'available-content-sha256:'+spec['content_sha256'],spec['content_sha256'],record['content'],
            record.get('url',''),spec['source_class'],'available-native:'+spec['native_id'],
            'legacy_available_capture',checksum(identity),record)
        return {source.native_id:source},{'primary':source.native_id},limitations

    def _receipt(self,op,component,state,result,binding):
        if state not in STATES:raise ValueError('Unknown component state')
        r=dict(schema='nexus.unified.component.v1',operation=op,component=component,
               binding=binding,state=state,result=result)
        return dict(r,sha256=checksum(r))

    def _checked(self,raw,op,component,binding):
        try:
            r=json.loads(raw);h=r.pop('sha256')
            if (checksum(r)!=h or r['operation']!=op or r['component']!=component
                    or r['binding']!=binding or r['state'] not in STATES):raise ValueError()
            return dict(r,sha256=h)
        except (ValueError,KeyError,TypeError):raise ProvenanceHeld('Corrupt/unbound component receipt') from None

    def _load(self,db,op,component,binding):
        row=db.execute('SELECT receipt FROM nexus_components WHERE operation=? AND component=?',(op,component)).fetchone()
        return None if row is None else self._checked(row[0],op,component,binding)

    @staticmethod
    def _ingestion_identity(job,snapshot):
        # Reader credentials, metadata, acceptance track and comparison roles are
        # evidence bindings, not the identity of the primary source ingestion.
        source=snapshot['sources'][snapshot['roles']['primary']]
        source_id=source['source_id']
        import re
        if re.fullmatch(r'[0-9a-fA-F]{32}|[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}',source_id):
            source_id=source_id.replace('-','').lower()
        return dict(source_id=source_id,revision=source['revision'] if job['track']=='forward' else None,
                    sha256=source['archive_sha256'],native_id=source['native_id'],native_sha256=source['native_sha256'])

    def _reject_duplicate(self,db,job,snapshot):
        incoming=self._ingestion_identity(job,snapshot)
        # Retained snapshots are authoritative, including pre-fix journals whose
        # nexus_ingestions keys contained metadata. No destructive reindex/reset.
        for op,plan,raw,binding in db.execute('SELECT operation,plan,snapshot,binding FROM nexus_runs'):
            old_plan,old_snapshot=json.loads(plan),json.loads(raw)
            if checksum(dict(plan=old_plan,snapshot=old_snapshot))!=binding:
                raise ProvenanceHeld('Corrupt retained ingestion binding')
            previous=self._ingestion_identity(old_plan,old_snapshot)
            same_source=incoming['source_id']==previous['source_id']
            same_revision=incoming['revision']==previous['revision']
            both_known=incoming['revision'] is not None and previous['revision'] is not None
            if same_source and both_known and same_revision:
                raise ProvenanceHeld('Existing source revision; reconcile original operation')
            if both_known and not same_revision:
                continue  # Distinct independently verified revisions remain distinct.
            if ((same_source and incoming['sha256']==previous['sha256']) or
                    (incoming['native_id'],incoming['native_sha256'])==
                    (previous['native_id'],previous['native_sha256'])):
                raise ProvenanceHeld('Existing capture; unknown legacy revision requires reconciliation')
        return checksum({k:incoming[k] for k in ('source_id','revision','sha256')})

    def _preparation_history(self,db,op,binding):
        receipts=[]
        for attempt,raw in db.execute('SELECT attempt,evidence FROM nexus_preparation_history WHERE operation=? ORDER BY attempt',(op,)):
            try:
                evidence=json.loads(raw);saved=evidence.pop('sha256')
                if (checksum(evidence)!=saved or evidence['operation']!=op or evidence['binding']!=binding
                        or evidence['attempt']!=attempt or attempt!=len(receipts)+1):raise ValueError()
                if set(evidence['receipts'])!=set(COMPONENTS):raise ValueError()
                for c,r in evidence['receipts'].items():
                    if r is not None:self._checked(canonical(r),op,c,binding)
                receipts.append(dict(attempt=attempt,sha256=saved,reason=evidence['reason']))
            except (ValueError,KeyError,TypeError):raise ProvenanceHeld('Corrupt preparation recovery history') from None
        return receipts

    def _resume_preparation(self,op,binding,native):
        # Exact input only. These are local pure adapters, never provider calls.
        # Any native claim (even before reservation) fences preparation recovery.
        with transaction(self.path) as db:
            db.execute('BEGIN IMMEDIATE')
            self._preparation_history(db,op,binding)
            retained={c:self._load(db,op,c,binding) for c in COMPONENTS}
            if not any(retained[c] and retained[c]['state'] in ('HELD','FAILED')
                       for c in ('csf','timeline','mastery')):return
            memory=retained['memory_forge']
            if memory and (memory['state']!='HELD' or memory['result'].get('reason') not in
                           ('PREPARATION_GATE_NOT_SATISFIED','NO_EXISTING_NATIVE_AUTHORIZATION')):return
            if native is not None and db.execute('SELECT 1 FROM ops WHERE id=?',(native,)).fetchone():return
            mastery=retained['mastery']
            if mastery and mastery['state']=='COMPLETED':
                expected={c:retained[c]['sha256'] for c in ('source','csf','timeline')}
                if mastery['result'].get('handoffs')!=expected:raise ProvenanceHeld('Corrupt preparation handoff')
            attempt=db.execute('SELECT coalesce(max(attempt),0)+1 FROM nexus_preparation_history WHERE operation=?',(op,)).fetchone()[0]
            evidence=dict(operation=op,binding=binding,attempt=attempt,receipts=retained,
                          reason='EXACT_INPUT_PURE_PREPARATION_RETRY_BEFORE_NATIVE_CLAIM')
            evidence=dict(evidence,sha256=checksum(evidence))
            db.execute('INSERT INTO nexus_preparation_history VALUES(?,?,?)',(op,attempt,canonical(evidence)))
            # Keep immutable history; replace only local preparation projections.
            db.execute('DELETE FROM nexus_components WHERE operation=?',(op,))

    def run(self,op):
        if op not in self.jobs:raise PermissionError('Unknown registered Nexus operation')
        job=self.jobs[op]
        with transaction(self.path) as db:
            hold=db.execute('SELECT plan FROM nexus_source_holds WHERE operation=?',(op,)).fetchone()
            if hold is not None and hold!=(canonical(job),):raise ProvenanceHeld('Changed held operation plan')
        try:sources,roles,limitations=self._sources(job)
        except Exception as error:
            # Retain a bounded checkpoint without treating unverified source
            # bytes as an accepted snapshot. Existing verified runs fail closed.
            with transaction(self.path) as db:
                db.execute('BEGIN IMMEDIATE')
                if db.execute('SELECT 1 FROM nexus_runs WHERE operation=?',(op,)).fetchone():raise
                r=self._receipt(op,'source','HELD',dict(reason='SOURCE_VERIFICATION_HELD',
                    error_type=type(error).__name__),checksum(job))
                existing=db.execute('SELECT plan FROM nexus_source_holds WHERE operation=?',(op,)).fetchone()
                if existing is not None and existing!=(canonical(job),):raise ProvenanceHeld('Changed held operation plan')
                db.execute('INSERT OR IGNORE INTO nexus_source_holds VALUES(?,?,?)',(op,canonical(job),canonical(r)))
            return self.retrieve(op)
        snapshot=dict(sources={k:vars(v) for k,v in sources.items()},roles=roles,limitations=limitations,track=job['track'],original_source_binding=job['source'])
        plan=canonical(job);raw=canonical(snapshot);binding=checksum(dict(plan=job,snapshot=snapshot))
        with transaction(self.path) as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT plan,snapshot,binding FROM nexus_runs WHERE operation=?',(op,)).fetchone()
            if row is None:
                if db.execute('SELECT 1 FROM nexus_runs WHERE binding=?',(binding,)).fetchone():
                    raise ProvenanceHeld('Source/operation already registered; reuse original operation')
                source_key=self._reject_duplicate(db,job,snapshot)
                previous=db.execute('SELECT operation FROM nexus_ingestions WHERE source_key=?',(source_key,)).fetchone()
                if previous is not None:raise ProvenanceHeld('Duplicate source ingestion; reuse original operation')
                db.execute('INSERT INTO nexus_ingestions VALUES(?,?)',(source_key,op))
                db.execute('INSERT INTO nexus_runs VALUES(?,?,?,?)',(op,plan,raw,binding))
            elif row!=(plan,raw,binding):raise ProvenanceHeld('Changed immutable Nexus input')
        self._resume_preparation(op,binding,job['native_operation'])
        primary=sources[roles['primary']]
        envelope=dict(document_id=primary.source_id,source_revision=primary.revision,
            expected_sha256=primary.archive_sha256,transcript=primary.text,source_url=primary.url)
        if job['track']=='legacy':envelope['provenance_track']='legacy_available_capture'
        # Pure component preparation is serialized with receipt commit. A killed
        # transaction rolls back and is safe to recompute; no provider callback.
        def pure(component,fn):
            with transaction(self.path) as db:
                db.execute('BEGIN IMMEDIATE')
                if self._load(db,op,component,binding) is not None:return
                try:state,result=fn()
                except PermissionError as e:state,result='HELD',dict(reason=type(e).__name__)
                except Exception as e:state,result='FAILED',dict(reason=type(e).__name__)
                receipt=self._receipt(op,component,state,result,binding)
                db.execute('INSERT INTO nexus_components VALUES(?,?,?)',(op,component,canonical(receipt)))
        pure('source',lambda:('COMPLETED',dict(track=job['track'],sources=[s.receipt() for s in sources.values()],
            historical_revision=job['source'].get('historical_revision'),limitations=limitations,
            certification='VERIFIED_ARCHIVE_BINDING' if job['track']=='forward' else 'HELD_HISTORICAL_CERTIFICATION',
            citations=[dict(native_id=s.native_id,source_id=s.source_id,revision=s.revision,
                            content_sha256=s.archive_sha256,evidence_ref=s.evidence_ref) for s in sources.values()])))
        pure('csf',lambda:('COMPLETED',dict(preparation=prepare_source(primary.text,document_id=primary.source_id,
            expected_sha256=primary.archive_sha256),findings=prepare_findings(envelope,job['claims']) if job['claims'] else [])))
        def timeline():
            if job['comparison'] is None:return 'NOT_APPLICABLE',dict(reason='NO_REGISTERED_TEMPORAL_QUESTION')
            r=compare_source_roles(sources,roles,job['comparison'])
            return ('COMPLETED' if r['status']=='COMPARISON_PREPARED' else 'HELD'),r
        pure('timeline',timeline)
        def mastery():
            prepared=prepare_tiered(envelope,job['claims'],source_class=primary.source_class)
            prior=self.retrieve(op)['components']
            return 'COMPLETED',dict(preparation=prepared,
                handoffs={c:prior[c]['sha256'] for c in ('source','csf','timeline')})
        pure('mastery',mastery)
        # Native stage has its own durable dispatch claim. Never recompute/send
        # after any interruption; native_step must reconcile original gateway op.
        native=job['native_operation']
        if native is None:
            pure('memory_forge',lambda:('HELD',dict(reason='NO_EXISTING_NATIVE_AUTHORIZATION')))
        else:
            ready=self.retrieve(op)['components']
            if any(ready[c]['state']!='COMPLETED' for c in ('source','csf','mastery')):
                pure('memory_forge',lambda:('HELD',dict(reason='PREPARATION_GATE_NOT_SATISFIED')))
                return self.retrieve(op)
            with transaction(self.path) as db:
                db.execute('BEGIN IMMEDIATE')
                previous=self._load(db,op,'memory_forge',binding)
                first=previous is None
                if first:
                    r=self._receipt(op,'memory_forge','HELD',dict(reason='DISPATCH_INTENT_RETAINED',native_operation=native),binding)
                    db.execute('INSERT INTO nexus_components VALUES(?,?,?)',(op,'memory_forge',canonical(r)))
            if previous is None or previous['state']=='HELD':
                try:result=self.native_step(native,snapshot,first)
                except Exception:result=dict(state='HELD',reason='NATIVE_OUTCOME_UNCERTAIN_RECONCILE_ONLY')
                state=result.pop('state')
                if state not in ('HELD','COMPLETED'):raise ProvenanceHeld('Unknown native result')
                r=self._receipt(op,'memory_forge',state,result,binding)
                with transaction(self.path) as db:
                    db.execute('BEGIN IMMEDIATE')
                    retained=self._load(db,op,'memory_forge',binding)
                    # An exact concurrent retry can recover an already committed
                    # completion; a slower HELD result cannot overwrite it.
                    if retained['state']!='COMPLETED':
                        db.execute('UPDATE nexus_components SET receipt=? WHERE operation=? AND component=?',
                                   (canonical(r),op,'memory_forge'))
        return self.retrieve(op)

    def retrieve(self,op):
        if op not in self.jobs:raise PermissionError('Unknown registered Nexus operation')
        with transaction(self.path) as db:
            row=db.execute('SELECT plan,snapshot,binding FROM nexus_runs WHERE operation=?',(op,)).fetchone()
            if row is None:
                hold=db.execute('SELECT plan,receipt FROM nexus_source_holds WHERE operation=?',(op,)).fetchone()
                if hold is None:raise ProvenanceHeld('No retained Nexus execution')
                binding=checksum(self.jobs[op])
                if hold[0]!=canonical(self.jobs[op]):raise ProvenanceHeld('Changed held operation plan')
                receipts={c:self._receipt(op,c,'HELD',dict(reason='UNVERIFIED_SOURCE_DEPENDENCY'),binding) for c in COMPONENTS}
                receipts['source']=self._checked(hold[1],op,'source',binding)
                result=dict(schema='nexus.unified.run.v1',operation=op,binding=binding,track=self.jobs[op]['track'],
                    components=receipts,durable_learning='HELD_EXISTING_REVIEW_AND_PUBLICATION_GATES',complete=False)
                return dict(result,sha256=checksum(result))
            if (row[0]!=canonical(self.jobs[op]) or checksum(dict(plan=json.loads(row[0]),snapshot=json.loads(row[1])))!=row[2]):
                raise ProvenanceHeld('Corrupt/unbound execution snapshot')
            history=self._preparation_history(db,op,row[2])
            receipts={c:self._load(db,op,c,row[2]) for c in COMPONENTS}
            mastery=receipts['mastery']
            if mastery and mastery['state']=='COMPLETED':
                expected={c:receipts[c]['sha256'] for c in ('source','csf','timeline')}
                if mastery['result'].get('handoffs')!=expected:raise ProvenanceHeld('Component handoff receipt mismatch')
            native=receipts['memory_forge']
            if native and native['state']=='COMPLETED':
                result=native['result'];native_op=self.jobs[op]['native_operation']
                evidence=db.execute('SELECT receipt FROM evidence WHERE op=?',(native_op,)).fetchone()
                state=db.execute('SELECT state FROM ops WHERE id=?',(native_op,)).fetchone()
                if (state!=('VERIFIED',) or evidence is None or json.loads(evidence[0])!=result.get('receipt')
                        or result.get('native_operation')!=native_op
                        or result.get('source_snapshot_sha256')!=checksum(json.loads(row[1]))):
                    raise ProvenanceHeld('Native retained receipt/handoff mismatch')
        result=dict(schema='nexus.unified.run.v1',operation=op,binding=row[2],track=self.jobs[op]['track'],
            components=receipts,durable_learning='HELD_EXISTING_REVIEW_AND_PUBLICATION_GATES',
            completion_scope='PREPARATION_AND_VERIFIED_INGESTION_ONLY',preparation_recovery_evidence=history,
            preparation_retry_policy='PURE_ONLY_BEFORE_NATIVE_CLAIM_OTHERWISE_RETAIN_HOLD_FOR_REMEDIATION',
            complete=all(r is not None and r['state'] in ('COMPLETED','NOT_APPLICABLE') for r in receipts.values()))
        return dict(result,sha256=checksum(result))
