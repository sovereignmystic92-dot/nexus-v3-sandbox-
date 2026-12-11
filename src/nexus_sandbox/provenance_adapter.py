"""Host-owned native/archive provenance and assessment journal.

Ports are independently authenticated READERS provided by trusted provisioning.
Their identity, independence and historical evidence remain host acceptance duties.
No native/source writer, current-search fallback or publication path exists here.
"""
from dataclasses import dataclass
from hashlib import sha256
import json
import re
from .mutation_gateway.gateway import transaction


class ProvenanceHeld(PermissionError):
    pass


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)


def checksum(value):
    return sha256(canonical(value).encode('utf-8')).hexdigest()


def evidence_read(port,*args):
    try:return port(*args)
    except Exception:raise ProvenanceHeld('Independent evidence read unavailable') from None


@dataclass(frozen=True)
class VerifiedSource:
    native_id: str
    native_sha256: str
    source_id: str
    revision: str
    archive_sha256: str
    text: str
    url: str
    source_class: str
    evidence_ref: str
    revision_resolution: str

    def receipt(self):
        return {k:v for k,v in vars(self).items() if k!='text'}


class ProvenanceAdapter:
    def __init__(self, *, journal_path, read_native, resolve_provenance, read_archive,
                 recover_revision=None, read_historical=None, after_verified_inputs=None):
        self.path=journal_path
        self.read_native=read_native
        self.resolve_provenance=resolve_provenance
        self.read_archive=read_archive
        self.recover_revision=recover_revision
        self.read_historical=read_historical
        self.after_verified_inputs=after_verified_inputs
        with transaction(self.path) as db:
            db.execute('CREATE TABLE IF NOT EXISTS provenance_assessments '
                       '(operation TEXT PRIMARY KEY, input_sha TEXT NOT NULL, '
                       'snapshot TEXT NOT NULL, state TEXT NOT NULL, receipt TEXT)')

    def verify_inputs(self, job):
        job=json.loads(canonical(job))
        if set(job)!={'roles','expected_sources','claims','comparison'}:
            raise ProvenanceHeld('Exact host job required')
        roles=job['roles']
        if type(roles) is not list or any(type(x) is not dict or set(x)!={'role','native_id'}
                or any(type(v) is not str or not v for v in x.values()) for x in roles):
            raise ProvenanceHeld('Explicit source roles required')
        labels=[x['role'] for x in roles]
        expected_roles={'primary'} if job['comparison'] is None else {'primary','comparison_left','comparison_right'}
        if len(labels)!=len(set(labels)) or set(labels)!=expected_roles:
            raise ProvenanceHeld('Unrelated, missing or duplicate role')
        pins={}
        if type(job['expected_sources']) is not list or not job['expected_sources']:
            raise ProvenanceHeld('Nonempty exact source set required')
        for p in job['expected_sources']:
            if type(p) is not dict or set(p)!={'source_id','revision','archive_sha256','source_class'}:
                raise ProvenanceHeld('Exact expected source set required')
            key=(p['source_id'],p['revision'],p['archive_sha256'])
            if (any(type(p[k]) is not str or not p[k].strip() for k in p)
                    or not re.fullmatch('[0-9a-f]{64}',p['archive_sha256'])
                    or key in pins or p['source_class'] not in ('documentary_source','fiction_commentary')):
                raise ProvenanceHeld('Duplicate source or unknown classification')
            pins[key]=p['source_class']
        verified={}
        for native_id in dict.fromkeys(x['native_id'] for x in roles):
            if type(native_id) is not str or not native_id:
                raise ProvenanceHeld('Exact native ID required')
            native=evidence_read(self.read_native,native_id)
            if (type(native) is not dict or native.get('id')!=native_id
                    or type(native.get('content')) is not str):
                raise ProvenanceHeld('Native ID/body unavailable')
            body_sha=sha256(native['content'].encode('utf-8')).hexdigest()
            binding=evidence_read(self.resolve_provenance,native_id,body_sha)
            if (type(binding) is not dict or binding.get('native_id')!=native_id
                    or binding.get('native_sha256')!=body_sha
                    or type(binding.get('evidence_ref')) is not str or not binding['evidence_ref'].strip()):
                raise ProvenanceHeld('Independent native provenance mismatch')
            # Never repair or rewrite the original native metadata.
            revision=binding.get('source_revision')
            resolution='recorded_exact_revision'
            if not revision:
                if self.recover_revision is None:
                    raise ProvenanceHeld('Historical revision missing')
                candidates=evidence_read(self.recover_revision,native_id,body_sha,binding.get('source_id'))
                if (type(candidates) is not list or len(candidates)!=1
                        or type(candidates[0]) is not dict):
                    raise ProvenanceHeld('Historical revision not uniquely established')
                witness=candidates[0]
                if (witness.get('kind')!='contemporaneous_revision_binding'
                        or not witness.get('evidence_ref') or not witness.get('source_revision')
                        or witness['evidence_ref']==binding['evidence_ref']
                        or any(witness.get(k)!=binding.get(k) for k in
                               ('native_id','native_sha256','source_id','archive_sha256'))):
                    raise ProvenanceHeld('Contemporaneous evidence mismatch')
                revision=witness['source_revision']
                resolution='independent_contemporaneous:'+witness['evidence_ref']
            pin=(binding.get('source_id'),revision,binding.get('archive_sha256'))
            if pin not in pins:
                raise ProvenanceHeld('Wrong source revision/digest or unrelated source')
            archived=evidence_read(self.read_archive,pin[0],pin[1])
            if (type(archived) is not dict or archived.get('source_id')!=pin[0]
                    or archived.get('revision')!=pin[1] or type(archived.get('raw')) is not bytes
                    or sha256(archived['raw']).hexdigest()!=pin[2]
                    or type(archived.get('url')) is not str):
                raise ProvenanceHeld('Archive bytes/revision mismatch')
            try:text=archived['raw'].decode('utf-8')
            except UnicodeError:raise ProvenanceHeld('Archive is not exact UTF-8') from None
            verified[native_id]=VerifiedSource(native_id,body_sha,*pin,text,archived['url'],pins[pin],
                                              binding['evidence_ref'],resolution)
        actual={(v.source_id,v.revision,v.archive_sha256) for v in verified.values()}
        if actual!=set(pins):
            raise ProvenanceHeld('Extra or missing verified source')
        return job,verified,{r['role']:r['native_id'] for r in roles}

    def assess(self, operation, job):
        if type(operation) is not str or not operation.strip() or len(operation)>256:
            raise ProvenanceHeld('Stable bounded assessment operation ID required')
        from .combined_knowledge import prepare_tiered
        from .provenance_timeline import compare_source_roles
        job,verified,roles=self.verify_inputs(job)
        snapshot=dict(job=job,sources={k:vars(v) for k,v in verified.items()},roles=roles)
        raw=canonical(snapshot);input_sha=sha256(raw.encode()).hexdigest()
        with transaction(self.path) as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT input_sha,snapshot,state,receipt FROM provenance_assessments WHERE operation=?',
                           (operation,)).fetchone()
            if row is not None:
                if row[0:2]!=(input_sha,raw):raise ProvenanceHeld('Changed verified assessment input')
                if row[2]=='COMPLETE':
                    receipt=json.loads(row[3]);saved=receipt.pop('sha256')
                    if checksum(receipt)!=saved:raise ProvenanceHeld('Corrupt retained receipt')
                    return dict(receipt,sha256=saved)
            else:
                db.execute('INSERT INTO provenance_assessments VALUES(?,?,?,?,NULL)',
                           (operation,input_sha,raw,'VERIFIED_INPUTS'))
        with transaction(self.path) as db:
            if db.execute('SELECT input_sha,snapshot,state FROM provenance_assessments WHERE operation=?',
                          (operation,)).fetchone()!=(input_sha,raw,'VERIFIED_INPUTS'):
                raise ProvenanceHeld('Input journal readback mismatch')
        if self.after_verified_inputs is not None:self.after_verified_inputs()
        primary=verified[roles['primary']]
        envelope=dict(document_id=primary.source_id,source_revision=primary.revision,
                      expected_sha256=primary.archive_sha256,transcript=primary.text,source_url=primary.url)
        assessment=prepare_tiered(envelope,job['claims'],source_class=primary.source_class)
        timeline=compare_source_roles(verified,roles,job['comparison'])
        receipt=dict(schema='nexus.provenance-assessment.v1',operation=operation,input_sha256=input_sha,
                     sources=[verified[k].receipt() for k in sorted(verified)],roles=roles,
                     assessment=assessment,timeline=timeline,provider_writes=0,durable_learning='HELD')
        receipt=dict(receipt,sha256=checksum(receipt));encoded=canonical(receipt)
        with transaction(self.path) as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT state,receipt FROM provenance_assessments WHERE operation=?',(operation,)).fetchone()
            if row==('VERIFIED_INPUTS',None):
                db.execute("UPDATE provenance_assessments SET state='COMPLETE',receipt=? WHERE operation=?",
                           (encoded,operation))
            elif row!=('COMPLETE',encoded):raise ProvenanceHeld('Conflicting assessment receipt')
        with transaction(self.path) as db:
            if db.execute('SELECT receipt FROM provenance_assessments WHERE operation=?',(operation,)).fetchone()!=(encoded,):
                raise ProvenanceHeld('Assessment receipt readback mismatch')
        return receipt

    def historical_citations(self, expected_lineage):
        """Exact retired/current ID + native-version lookup, never current search.

        None from read_historical means confirmed unavailable for that exact
        version, not a search miss. Native token and plain content digest differ.
        """
        if self.read_historical is None:raise ProvenanceHeld('Protected historical reader unavailable')
        specs=json.loads(canonical(expected_lineage))
        if type(specs) is not list or not specs:raise ProvenanceHeld('Nonempty exact historical lineage required')
        ids=[];records=[]
        for spec in specs:
            if (type(spec) is not dict or set(spec)!={'native_id','content_sha256','native_version_hash'}
                    or any(type(x) is not str or not x for x in spec.values())
                    or spec['native_id'] in ids):raise ProvenanceHeld('Exact historical lineage required')
            ids.append(spec['native_id'])
            record=evidence_read(self.read_historical,spec['native_id'],spec['native_version_hash'])
            if record is None:
                return dict(status='UNAVAILABLE',native_id=spec['native_id'],native_version_hash=spec['native_version_hash'],
                            reason='EXACT_HISTORICAL_CITATION_UNAVAILABLE',provider_writes=0)
            if (type(record) is not dict or record.get('id')!=spec['native_id'] or record.get('native_version_hash')!=spec['native_version_hash']
                    or type(record.get('content')) is not str
                    or sha256(record['content'].encode()).hexdigest()!=spec['content_sha256']
                    or record.get('state') not in ('retired','current') or not record.get('citation_ref')):
                raise ProvenanceHeld('Historical ID/body/version mismatch')
            records.append(dict(native_id=record['id'],content_sha256=spec['content_sha256'],
                                content=record['content'],
                                native_version_hash=record['native_version_hash'],state=record['state'],
                                replaced_by=record.get('replaced_by'),citation_ref=record['citation_ref']))
        if not records:raise ProvenanceHeld('Historical lineage empty')
        for i,r in enumerate(records):
            if i<len(records)-1:
                if r['state']!='retired' or r['replaced_by']!=records[i+1]['native_id']:
                    raise ProvenanceHeld('Historical lineage mismatch')
            elif r['state']!='current' or r['replaced_by'] is not None:
                raise ProvenanceHeld('Terminal current lineage unavailable')
        receipt=dict(status='VERIFIED_EXACT_LINEAGE',records=records,provider_writes=0)
        return dict(receipt,sha256=checksum(receipt))
