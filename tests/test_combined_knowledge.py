import copy
from dataclasses import replace
import hashlib
import unittest

from nexus_sandbox.combined_knowledge import bind_comparison, prepare_combined
from nexus_sandbox.offline_timeline import DateEvidence
from nexus_sandbox.csf_source_intake import prepare_findings
from test_knowledge_mastery_cycle import fixture


class CombinedTests(unittest.TestCase):
    def setUp(self):
        text = "α Trial began October 2025. Review filed February 2026."
        data = text.encode()
        sha = hashlib.sha256(data).hexdigest()
        self.env = dict(document_id="fixture", source_revision="r1", expected_sha256=sha,
                        transcript=text, source_url="https://app.notion.com/p/synthetic")
        def event(word, start, end):
            return (DateEvidence("fixture", "r1", sha, data.index(word.encode()), word,
                                 "reported_event", "historical"), start, end)
        self.left = event("October 2025", 0, data.index(b"."))
        self.right = event("February 2026", data.index(b"Review"), len(data))
        self.claims = {"one": dict(segment_id="seg-0001", assertion="A bounded comparison.",
            domain_id="gov_coordination", claim_type="scenario", systemic_role="resilience_factor",
            confidence_level="unassessed", confidence_rationale="Synthetic.")}
        self.state = fixture()
        self.state["route_record"].update(source_id="fixture", output_source_id="fixture",
            source_revision="r1", source_sha256=sha, output_source_sha256=sha)
        self.pin = self.receipt()["sha256"]
        ref = prepare_findings(self.env, self.claims)[0]["payload_sha256"]
        for item in [self.state["candidate"], *self.state["history_records"]]:
            item.update(source_refs=["fixture"], evidence_refs=[ref, self.pin])

    def receipt(self):
        return bind_comparison(self.env, self.left, self.right, relation="analogy")

    def invoke(self, relation="analogy"):
        return prepare_combined(self.env, self.claims, self.left, self.right,
                                relation=relation, mastery=self.state)

    def test_bound_analogical_comparison_and_offline_stop(self):
        before = copy.deepcopy(self.state)
        receipt = self.receipt()
        self.assertEqual(receipt["left"]["precision"], "month")
        self.assertEqual(receipt["order"], "before")
        self.assertEqual(self.pin, receipt["sha256"])
        self.assertEqual(self.invoke()["mastery"].status, "BLOCKED")
        self.assertEqual(self.state, before)
        with self.assertRaises(ValueError):
            self.invoke("cause")
        with self.assertRaises(ValueError):
            self.invoke("chronology_only")

    def test_changed_span_or_event_basis_invalidates_pin(self):
        event, start, end = self.left
        self.left = (event, start + 3, end)
        with self.assertRaises(ValueError):
            self.invoke()
        self.left = (replace(event, basis="recorded"), start, end)
        self.assertEqual(self.receipt()["order"], "indeterminate")
        with self.assertRaises(ValueError):
            self.invoke()

    def test_bad_utf8_span_and_wrong_revision_rejected(self):
        event, _, end = self.left
        self.left = (event, 1, end)
        with self.assertRaises(ValueError):
            self.receipt()
        self.left = (replace(event, revision="other"), 0, end)
        with self.assertRaises(ValueError):
            self.receipt()

    def test_candidate_and_history_require_exact_refs(self):
        self.state["history_records"][0]["evidence_refs"] = [self.env["expected_sha256"]]
        with self.assertRaises(ValueError):
            self.invoke()

    def test_causal_links_in_analogy_are_rejected(self):
        self.claims["one"]["causal_links"] = [{"relation":"causes"}]
        with self.assertRaises(ValueError):
            self.invoke()

    def test_event_pair_order_and_route_are_bound(self):
        self.left, self.right = self.right, self.left
        self.assertEqual(self.receipt()["order"], "after")
        with self.assertRaises(ValueError):
            self.invoke()
        self.left, self.right = self.right, self.left
        self.state["route_record"]["source_revision"] = "wrong"
        with self.assertRaises(ValueError):
            self.invoke()

    def test_two_document_receipt_and_handoff(self):
        supporting = dict(self.env, document_id="two", source_revision="v3")
        event, start, end = self.right
        self.right = (replace(event, path="two", revision="v3"), start, end)
        args = dict(relation="analogy", supporting_sources=[supporting])
        receipt = bind_comparison(self.env, self.left, self.right, **args)
        for item in [self.state["candidate"], *self.state["history_records"]]:
            item["source_refs"].append("two")
            item["evidence_refs"] = [receipt["sha256"] if v == self.pin else v
                                     for v in item["evidence_refs"]]
        result = prepare_combined(self.env, self.claims, self.left, self.right,
                                  mastery=self.state, **args)
        self.assertEqual(result["comparison"], receipt)
        self.assertEqual(result["mastery"].provider_writes, 0)
