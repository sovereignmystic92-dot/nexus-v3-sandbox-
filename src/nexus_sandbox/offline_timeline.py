"""Offline AT01/AT02 comparison of caller-annotated, source-reported ISO dates."""
from calendar import monthrange
from dataclasses import dataclass
from datetime import date
import re

from hashlib import sha256


@dataclass(frozen=True)
class TimelineSource:
    path: str
    revision: str
    data: bytes

    @property
    def digest(self):
        return sha256(self.data).hexdigest()


MONTHS = "January February March April May June July August September October November December".split()


@dataclass(frozen=True)
class DateEvidence:
    path: str
    revision: str
    digest: str
    start: int  # UTF-8 byte offset
    value: str
    basis: str
    domain: str


def _bounds(sources, evidence):
    source = sources[evidence.path]
    if (source.path, source.revision, source.digest) != (evidence.path, evidence.revision, evidence.digest):
        raise ValueError("source binding mismatch")
    data = source.data
    if (not evidence.path or not evidence.revision.strip()
            or evidence.basis not in {"reported_event", "recorded", "uncertain"}
            or evidence.domain not in {"historical", "fictional"}):
        raise ValueError("invalid source annotation")
    iso = evidence.value
    narrative = re.fullmatch(r"([A-Za-z]+) ([0-9]{4})", iso)
    if narrative and narrative[1] in MONTHS:
        iso = f"{narrative[2]}-{MONTHS.index(narrative[1]) + 1:02d}"
    if not re.fullmatch(r"[0-9]{4}(?:-[0-9]{2}(?:-[0-9]{2})?)?", iso):
        raise ValueError("expected a year, month or day")
    start = evidence.start
    end = start + len(evidence.value)
    if (type(start) is not int or start < 0 or data[start:end] != evidence.value.encode()
            or re.search(rb"[A-Za-z0-9-]$", data[:start]) or re.match(rb"[A-Za-z0-9-]", data[end:])):
        raise ValueError("date does not match the complete source literal")
    parts = list(map(int, iso.split("-")))
    year = parts[0]
    month = parts[1] if len(parts) > 1 else 1
    last_month = month if len(parts) > 1 else 12
    day = parts[2] if len(parts) == 3 else 1
    last_day = day if len(parts) == 3 else monthrange(year, last_month)[1]
    return date(year, month, day), date(year, last_month, last_day)


def compare_events(sources, left, right):
    """Return only warranted chronological order. Fictional calendars need a separate scope."""
    first, second = _bounds(sources, left), _bounds(sources, right)
    order = "indeterminate"
    if (left.basis == right.basis == "reported_event"
            and left.domain == right.domain == "historical"):
        if first[1] < second[0]:
            order = "before"
        elif second[1] < first[0]:
            order = "after"
    return dict(left=left, right=right, order=order, relation="chronology_only")
