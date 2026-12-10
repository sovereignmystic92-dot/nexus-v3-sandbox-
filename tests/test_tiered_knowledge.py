import copy
import unittest
import test_combined_knowledge
from nexus_sandbox.combined_knowledge import prepare_tiered


class TieredTests(unittest.TestCase):
    def setUp(self):
        f = test_combined_knowledge.CombinedTests()
        f.setUp()
        self.f = f

    def call(self, **kw):
        return prepare_tiered(self.f.env, self.f.claims,
                              **({"source_class": "fiction_commentary"} | kw))

    def test_assessment_and_synthesis_do_not_require_dates(self):
        result = self.call()
        self.assertEqual(result["assessment"]["candidate_count"], 1)
        self.assertEqual(result["synthesis"]["status"], "CANDIDATE_ONLY")
        self.assertEqual(result["synthesis"]["candidates"][0]["scope"], "fictional_illustration_only")
        self.assertEqual(result["timeline"]["status"], "HELD_NO_DATE_COMPARISON")
        self.assertEqual(result["durable_learning"]["reason"], "FICTION_NOT_EMPIRICAL_EVIDENCE")
        self.assertEqual(result["provider_writes"], 0)

    def test_replay_is_exact_and_does_not_modify_inputs(self):
        before = copy.deepcopy((self.f.env, self.f.claims))
        self.assertEqual(self.call(), self.call())
        self.assertEqual((self.f.env, self.f.claims), before)

    def test_source_change_and_evidence_inflation_fail(self):
        with self.assertRaises(ValueError):
            self.call(source_class="unspecified")
        self.f.claims["one"]["confidence_level"] = "high"
        with self.assertRaises(ValueError):
            self.call()
        self.f.claims["one"]["confidence_level"] = "unassessed"
        self.f.env["transcript"] += "different"
        with self.assertRaises(ValueError):
            self.call()

    def test_reviewless_dated_comparison_is_not_durable_learning(self):
        binding = dict(left=self.f.left, right=self.f.right, relation="analogy",
                       supporting_sources=())
        result = self.call(source_class="documentary_source", temporal=binding)
        self.assertEqual(result["timeline"]["comparison"]["order"], "before")
        self.assertEqual(result["durable_learning"]["status"], "HELD")
        self.assertEqual(result["provider_writes"], 0)
        with self.assertRaises(ValueError):
            self.call(temporal=binding)
        binding["left"] = (self.f.left[0], 1, self.f.left[2])
        with self.assertRaises(ValueError):
            self.call(source_class="documentary_source", temporal=binding)

    def test_verified_source_with_no_annotations_is_assessed(self):
        result = prepare_tiered(self.f.env, None, source_class="fiction_commentary")
        self.assertEqual(result["assessment"]["candidate_count"], 0)
        self.assertEqual(result["synthesis"]["candidates"], [])
        self.assertEqual(result["provider_writes"], 0)
