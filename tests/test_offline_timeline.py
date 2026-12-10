import unittest
from dataclasses import replace

from nexus_sandbox.offline_timeline import TimelineSource as Source
from nexus_sandbox.offline_timeline import DateEvidence, compare_events


class TimelineTests(unittest.TestCase):
    def setUp(self):
        self.source = Source("fixture", "r1", b"Event A: 2020-02. Event B: 2020-03-10. Recorded: 2021. Season: 2020.")
        self.sources = {self.source.path: self.source}
        self.a = self.annotation(b"2020-02")
        self.b = self.annotation(b"2020-03-10")

    def annotation(self, value):
        return DateEvidence("fixture", "r1", self.source.digest, self.source.data.rindex(value),
                            value.decode(), "reported_event", "historical")

    def compare(self, a, b):
        return compare_events(self.sources, a, b)

    def test_order_preserves_precision_and_is_not_cause(self):
        result = self.compare(self.a, self.b)
        self.assertEqual(result["order"], "before")
        self.assertEqual(result["relation"], "chronology_only")
        self.assertEqual(result["left"].value, "2020-02")
        self.assertEqual(self.compare(self.b, self.a)["order"], "after")

    def test_overlap_is_indeterminate(self):
        self.assertEqual(self.compare(self.a, self.annotation(b"2020"))["order"], "indeterminate")

    def test_recorded_uncertain_or_mixed_fictional_dates(self):
        for basis in ("recorded", "uncertain"):
            date = replace(self.annotation(b"2021"), basis=basis)
            self.assertEqual(self.compare(self.a, date)["order"], "indeterminate")
        self.assertEqual(self.compare(self.a, replace(self.b, domain="fictional"))["order"],
                         "indeterminate")

    def test_tampered_evidence_fails_even_when_uncertain(self):
        for change in (dict(digest="0"*64), dict(revision="r2"), dict(start=-1),
                       dict(start=0), dict(value="2020-02-31"), dict(path="missing")):
            with self.subTest(change=change), self.assertRaises((ValueError, KeyError)):
                self.compare(replace(self.a, basis="uncertain", **change), self.b)
