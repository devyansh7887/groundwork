import unittest

from analysis_contract import cache_key, exact_definition, score_claims


class AnalysisContractTests(unittest.TestCase):
    def test_multiple_facts_per_claim(self):
        self.assertEqual(score_claims(2, 2, 1, ["supported"])["precision"], 100)

    def test_unlabelled(self):
        self.assertIsNone(score_claims(2, 2, 1)["precision"])

    def test_empty_predictions(self):
        self.assertEqual(
            score_claims(0, 2, 0, []),
            {"coverage": 0, "precision": None, "predictions": 0},
        )

    def test_no_references(self):
        self.assertIsNone(score_claims(0, 0, 1)["coverage"])

    def test_incomplete_labels(self):
        with self.assertRaises(ValueError):
            score_claims(1, 2, 2, ["supported"])

    def test_unsupported_claims_stay_in_denominator(self):
        scores = score_claims(
            1, 2, 4, ["supported", "contradicted", "insufficient", "supported"]
        )
        self.assertEqual(scores["precision"], 50)

    def test_bad_counts(self):
        for counts in [(3, 2, 1), (1, 2, 0), (-1, 2, 2)]:
            with self.assertRaises(ValueError):
                score_claims(*counts)

    def test_exact_symbol(self):
        graph = {"files": ["a.py", "b.py"], "nodes": [{"id": "a.py:save_user"}]}
        self.assertTrue(exact_definition(graph, "a.py", "save_user"))
        self.assertFalse(exact_definition(graph, "b.py", "save_user"))
        self.assertFalse(exact_definition(graph, "a.py", "save"))

    def test_cache_isolation(self):
        keys = {
            cache_key(sha, mode)
            for sha in ("a" * 40, "b" * 40)
            for mode in ("technical", "eli5", "tldr")
        }
        self.assertEqual(len(keys), 6)


class PairedTests(unittest.TestCase):
    def test_missing_and_timeout(self):
        from bench.paired import summarize

        r = summarize(
            ["a", "b"],
            [
                {
                    "case": "a",
                    "arm": "groundwork",
                    "status": "solved",
                    "reproduced": True,
                    "applies": True,
                    "fixed": True,
                    "suite_clean": True,
                    "seconds": 4,
                },
                {"case": "a", "arm": "baseline", "status": "timeout", "seconds": 10},
            ],
        )
        self.assertEqual(r["paired"], 1)
        self.assertEqual(r["wins"], 1)
        self.assertEqual(r["excluded_pairs"], 1)
        self.assertEqual(r["groundwork"]["solved_fraction"], 0.5)
        self.assertIsNone(r["groundwork"]["usd_per_solve"])

    def test_unsubstantiated_pass(self):
        from bench.paired import summarize

        with self.assertRaises(ValueError):
            summarize(["a"], [{"case": "a", "arm": "baseline", "status": "solved"}])

    def test_duplicate(self):
        from bench.paired import summarize

        with self.assertRaises(ValueError):
            summarize(["a"], [{"case": "a", "arm": "baseline", "status": "wrong"}] * 2)

    def test_regression(self):
        from bench.paired import summarize

        r = summarize(
            ["a"],
            [
                {
                    "case": "a",
                    "arm": "baseline",
                    "status": "solved",
                    "reproduced": True,
                    "applies": True,
                    "fixed": True,
                    "suite_clean": True,
                    "seconds": 1,
                    "usd": 0.03,
                },
                {"case": "a", "arm": "groundwork", "status": "wrong"},
            ],
        )
        self.assertEqual(r["paired_delta"], -1)
        self.assertEqual(r["baseline"]["usd_per_solve"], 0.03)
