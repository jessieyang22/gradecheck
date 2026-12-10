import json
import os
import tempfile
import unittest

from gradecheck.calibrate import calibrate
from gradecheck.compare import compare_models, grader_flips_ranking
from gradecheck.data import load, to_label
from gradecheck.diagnose import diagnose
from helpers import simulate

DEMO = os.path.join(os.path.dirname(__file__), "..", "examples", "finance_demo.jsonl")


def row(i, model="a", **kw):
    r = {"id": str(i), "model": model, "task": "all", "question": f"q{i}", "reference": "1", "answer": "1"}
    r.update(kw)
    r["humans"] = [r[k] for k in sorted(r) if k.startswith("human") and k != "humans" and r[k] is not None]
    r["grader_runs"] = [r[k] for k in sorted(r) if k.startswith("grader") and k != "grader_runs"
                        and r[k] is not None]
    return r


class TestLabels(unittest.TestCase):
    def test_to_label(self):
        self.assertEqual(to_label("PASS"), 1)
        self.assertEqual(to_label("Incorrect"), 0)
        self.assertEqual(to_label(True), 1)
        self.assertEqual(to_label("3"), 3)
        self.assertEqual(to_label("0.5"), 0.5)
        self.assertIsNone(to_label(""))
        self.assertIsNone(to_label("n/a"))
        with self.assertRaises(ValueError):
            to_label("maybe")

    def test_load_csv_and_jsonl(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.csv")
            with open(p, "w") as fh:
                fh.write("ID,Model,Grader,Human,human_2,grader_2\n1,m,pass,fail,fail,pass\n2,m,0,,,\n")
            rows = load(p)
            self.assertEqual(rows[0]["grader"], 1)
            self.assertEqual(rows[0]["humans"], [0, 0])
            self.assertEqual(rows[0]["grader_runs"], [1, 1])
            self.assertIsNone(rows[1]["human"])
            p2 = os.path.join(d, "x.jsonl")
            with open(p2, "w") as fh:
                fh.write(json.dumps({"id": 5, "grader": True}) + "\n\n")
            r2 = load(p2)
            self.assertEqual(r2[0]["id"], "5")
            self.assertEqual(r2[0]["model"], "model")


class TestCalibrate(unittest.TestCase):
    def test_known_confusion(self):
        rows = [row(i, grader=g, human=h) for i, (g, h) in
                enumerate([(1, 1)] * 6 + [(1, 0)] * 2 + [(0, 1)] * 1 + [(0, 0)] * 1)]
        o = calibrate(rows, n_boot=100)["overall"]
        self.assertEqual(o["n"], 10)
        self.assertAlmostEqual(o["agreement"], 0.7)
        self.assertAlmostEqual(o["sensitivity"], 6 / 7)
        self.assertAlmostEqual(o["specificity"], 1 / 3)
        self.assertEqual(o["false_pass"], 2)
        self.assertAlmostEqual(o["leniency"], 0.8 - 0.7)

    def test_recovers_simulated_rates(self):
        o = calibrate(simulate(n_human=2000, n_items=2000, seed=5), n_boot=100)["overall"]
        self.assertAlmostEqual(o["sensitivity"], 0.9, delta=0.03)
        self.assertAlmostEqual(o["specificity"], 0.8, delta=0.04)

    def test_scores(self):
        rows = [row(i, grader=g, human=h) for i, (g, h) in enumerate([(5, 5), (4, 5), (3, 3), (1, 2)])]
        res = calibrate(rows)
        self.assertFalse(res["binary"])
        self.assertAlmostEqual(res["overall"]["mean_difference"], -0.5)

    def test_human_agreement(self):
        rows = [row(i, grader=1, human=1, human_2=1 if i else 0) for i in range(10)]
        self.assertIn("human_agreement", calibrate(rows, n_boot=50))

    def test_no_pairs(self):
        with self.assertRaises(ValueError):
            calibrate([row(1, grader=1)])


class TestDiagnose(unittest.TestCase):
    def checks(self, rows):
        return {f["check"]: f for f in diagnose(rows)}

    def test_duplicates_and_keys(self):
        rows = [row(1, grader=1), row(1, grader=1), row(2, reference="TBD", grader=0),
                row(3, question="q1", grader=1)]
        c = self.checks(rows)
        self.assertIn("duplicate_rows", c)
        self.assertIn("placeholder_reference", c)
        self.assertIn("duplicate_questions", c)
        self.assertIn("no_human_labels", c)

    def test_suspect_key(self):
        rows = [row(1, model="a", grader=0, human=1), row(1, model="b", grader=0),
                row(2, model="a", grader=0), row(2, model="b", grader=0)]
        c = self.checks(rows)
        self.assertEqual(c["key_or_grader_suspect"]["ids"], ["1"])
        self.assertEqual(c["every_model_fails"]["ids"], ["2"])

    def test_inconsistent_grader(self):
        rows = [row(i, grader=1, grader_2=1 if i % 3 else 0) for i in range(9)]
        f = self.checks(rows)["grader_inconsistent"]
        self.assertEqual(f["severity"], "high")
        self.assertAlmostEqual(f["flip_share"], 3 / 9)

    def test_length_bias(self):
        rows = [row(i, human=0, grader=int(i >= 10), answer="x" * (i + 1)) for i in range(20)]
        rows += [row(100 + i, human=1, grader=1, answer="y") for i in range(10)]
        self.assertIn("length_bias", self.checks(rows))

    def test_demo_finds_planted_problems(self):
        c = self.checks(load(DEMO))
        self.assertIn("key_or_grader_suspect", c)
        self.assertIn("duplicate_questions", c)
        self.assertIn("unitless_numeric_key", c)
        self.assertIn("q18", c["every_model_fails"]["ids"])


class TestCompare(unittest.TestCase):
    def test_paired(self):
        rows = [row(i, model="a", grader=1) for i in range(10)] + \
               [row(i, model="b", grader=int(i < 4)) for i in range(10)]
        c = compare_models(rows, "a", "b", n_boot=200)
        self.assertAlmostEqual(c["difference"], 0.6)
        self.assertEqual((c["a_wins"], c["b_wins"]), (6, 0))
        self.assertAlmostEqual(c["p_value"], 2 * 0.5 ** 6)

    def test_flip(self):
        rows = []
        for i in range(10):
            rows.append(row(i, model="a", grader=1, human=int(i < 3)))
            rows.append(row(i, model="b", grader=int(i < 5), human=int(i < 8)))
        self.assertFalse(grader_flips_ranking(rows, "a", "b")["same_direction"])

    def test_no_overlap(self):
        with self.assertRaises(ValueError):
            compare_models([row(1, model="a", grader=1), row(2, model="b", grader=1)], "a", "b")


if __name__ == "__main__":
    unittest.main()
