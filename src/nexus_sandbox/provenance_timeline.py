"""Strict explicit English adoption dates and separate primary/endpoint roles."""
from datetime import date
from hashlib import sha256
import re
from .provenance_adapter import ProvenanceHeld,checksum

MONTHS='January February March April May June July August September October November December'.split()


def parse_adoption_date(source,start,end):
    raw=source.text.encode('utf-8')
    if sha256(raw).hexdigest()!=source.archive_sha256:
        raise ProvenanceHeld('Date source bytes changed')
    if type(start) is not int or type(end) is not int or not 0<=start<end<=len(raw):
        raise ProvenanceHeld('Exact date byte span required')
    try:literal=raw[start:end].decode('utf-8')
    except UnicodeError:raise ProvenanceHeld('Date span splits UTF-8') from None
    match=re.fullmatch(r'([0-9]{1,2}) ('+'|'.join(MONTHS)+r') ([0-9]{4})',literal)
    if (match is None or re.search(rb'[A-Za-z0-9/-]$',raw[:start])
            or re.match(rb'[A-Za-z0-9/-]',raw[end:])):
        raise ProvenanceHeld('Ambiguous or unsupported adoption date literal')
    try:iso=date(int(match[3]),MONTHS.index(match[2])+1,int(match[1])).isoformat()
    except ValueError:raise ProvenanceHeld('Invalid calendar date') from None
    return dict(iso=iso,literal=literal,start_byte=start,end_byte=end,
                source_id=source.source_id,source_revision=source.revision,
                source_sha256=source.archive_sha256,span_sha256=sha256(raw[start:end]).hexdigest())


def compare_source_roles(sources,roles,comparison):
    if comparison is None:return dict(status='HELD_NO_DATE_COMPARISON',durable_publication='HELD')
    if set(roles)!={'primary','comparison_left','comparison_right'}:
        raise ProvenanceHeld('Explicit primary and endpoint roles required')
    if type(comparison) is not dict or set(comparison)!={'relation','left','right'} or comparison['relation']!='chronology_only':
        raise ProvenanceHeld('Chronology-only comparison required')
    if any(sources[roles[r]].source_class!='documentary_source' for r in roles):
        return dict(status='HELD_FICTION_NOT_EMPIRICAL',durable_publication='HELD')
    events={}
    for side in ('left','right'):
        span=comparison[side]
        if type(span) is not dict or set(span)!={'start_byte','end_byte'}:
            raise ProvenanceHeld('Exact endpoint span required')
        source=sources[roles['comparison_'+side]]
        events[side]=parse_adoption_date(source,span['start_byte'],span['end_byte'])
    if events['left']==events['right']:raise ProvenanceHeld('Duplicate comparison endpoint')
    order='before' if events['left']['iso']<events['right']['iso'] else (
        'after' if events['right']['iso']<events['left']['iso'] else 'same_date')
    receipt=dict(status='COMPARISON_PREPARED',relation='chronology_only',order=order,
                 primary_native_id=roles['primary'],left=events['left'],right=events['right'],
                 causal_inference='NOT_ESTABLISHED',durable_publication='HELD')
    return dict(receipt,sha256=checksum(receipt))
