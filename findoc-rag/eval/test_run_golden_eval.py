import json
import unittest

from run_golden_eval import (
    normalized,
    is_provider_offline,
    reject_duplicate_keys,
    required_fact_matches,
    retrieval_metrics,
    score_answer,
    summarize_results,
)


class GoldenEvalTest(unittest.TestCase):
    def test_duplicate_json_keys_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "Duplicate JSON key: question"):
            json.loads(
                '{"question":"first","question":"second"}',
                object_pairs_hook=reject_duplicate_keys,
            )

    def test_normalization_ignores_markdown_and_unicode_punctuation(self):
        self.assertEqual(
            normalized("**owned by the Client** — Year 2"),
            normalized("owned by the Client - Year 2"),
        )

    def test_required_fact_supports_semantic_text_alternatives(self):
        self.assertTrue(required_fact_matches(
            normalized("The agreement is governed by the laws of the Republic of Singapore."),
            {"anyOf": ["laws of Singapore", "laws of the Republic of Singapore"]},
        ))

    def test_provider_fallback_is_classified_as_not_evaluated(self):
        self.assertTrue(is_provider_offline("[Offline mode — LLM unavailable] fallback"))
        self.assertFalse(is_provider_offline("The agreement is governed by Singapore law."))

    def test_contextual_cap_is_not_mistaken_for_applied_credit_band(self):
        case = {
            "requiredFacts": ["20%"],
            "forbiddenFacts": [{
                "pattern": r"(?:applicable|service) credit\s*(?:is|of|=|:)?\s*(?:\*\*)?50\s*%",
                "description": "50% applied as service credit",
            }],
        }
        answer = "The applicable service credit is 20%; the overall monthly cap is 50%."
        self.assertEqual(score_answer(answer, case), ([], []))
        self.assertEqual(
            score_answer("The applicable service credit is 50%.", case)[1],
            [case["forbiddenFacts"][0]],
        )

    def test_retrieval_metrics_measure_evidence_rank(self):
        metrics = retrieval_metrics(
            ["Unrelated paragraph.", "Section 5.2 penalty SGD 500.", "Section 4 SLA credit 20%."],
            [["Section 5.2"], ["Section 4"]],
        )
        self.assertEqual(metrics["sourceRecallAtK"], 1.0)
        self.assertEqual(metrics["sourceMrr"], 0.5)
        self.assertGreater(metrics["sourceNdcg"], 0.56)
        self.assertLess(metrics["sourceNdcg"], 0.57)
        self.assertLessEqual(metrics["sourceNdcg"], 1.0)

    def test_recall_at_k_excludes_relevant_evidence_below_k(self):
        metrics = retrieval_metrics(
            ["Generic terms.", "Rare retention clause."],
            [["Rare retention clause"]],
            k=1,
        )

        self.assertEqual(metrics["sourceRecallAtK"], 0.0)
        self.assertEqual(metrics["sourceMrr"], 0.0)
        self.assertEqual(metrics["sourceNdcg"], 0.0)

    def test_retrieval_metrics_are_undefined_without_relevance_labels(self):
        metrics = retrieval_metrics(["Any content"], [])
        self.assertIsNone(metrics["sourceRecallAtK"])
        self.assertIsNone(metrics["sourceMrr"])
        self.assertIsNone(metrics["sourceNdcg"])

    def test_summary_excludes_provider_offline_cases_from_quality_denominator(self):
        summary = summarize_results([
            {"passed": True, "providerOffline": False},
            {"passed": False, "providerOffline": False},
            {"passed": None, "providerOffline": True},
        ])

        self.assertEqual(summary["total"], 3)
        self.assertEqual(summary["evaluated"], 2)
        self.assertEqual(summary["passed"], 1)
        self.assertEqual(summary["failed"], 1)
        self.assertEqual(summary["notEvaluated"], 1)
        self.assertEqual(summary["passRate"], 0.5)

    def test_summary_reports_no_quality_rate_when_all_generation_is_offline(self):
        summary = summarize_results([{"passed": None, "providerOffline": True}])

        self.assertIsNone(summary["passRate"])
        self.assertEqual(summary["failed"], 0)
        self.assertEqual(summary["notEvaluated"], 1)


if __name__ == "__main__":
    unittest.main()
