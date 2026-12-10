import unittest

from gradecheck.estimate import (corrected_pass_rate, plan_kappa_sample_size, plan_sample_size,
                                 ppi_pass_rate, _rg)
from helpers import simulate


class TestRoganGladen(unittest.TestCase):
    def test_formula(self):
        # true 0.6, sens 0.9, spec 0.8: observed = 0.6*0.9 + 0.4*0.2 = 0.62
        self.assertAlmostEqual(_rg(0.62, 0.9, 0.8), 0.6)

    def test_useless_grader(self):
        self.assertNotEqual(_rg(0.5, 0.5, 0.5), _rg(0.5, 0.5, 0.5))  # nan

    def test_recovers_truth_on_average(self):
        ests = [corrected_pass_rate(simulate(seed=s), n_boot=100, seed=s)["corrected_pass_rate"]
                for s in range(40)]
        self.assertAlmostEqual(sum(ests) / len(ests), 0.6, delta=0.02)

    def test_needs_both_classes(self):
        rows = simulate(true=1.0, n_items=50, n_human=20)
        res = corrected_pass_rate(rows, n_boot=50)
        self.assertNotEqual(res["corrected_pass_rate"], res["corrected_pass_rate"])

    def test_no_labels(self):
        with self.assertRaises(ValueError):
            corrected_pass_rate(simulate(n_human=0))


class TestPPI(unittest.TestCase):
    def test_unbiased_and_covers(self):
        hits, ests = 0, []
        for s in range(150):
            r = ppi_pass_rate(simulate(seed=100 + s))
            ests.append(r["estimate"])
            hits += r["ci"][0] <= 0.6 <= r["ci"][1]
        self.assertAlmostEqual(sum(ests) / len(ests), 0.6, delta=0.01)
        self.assertGreaterEqual(hits / 150, 0.90)

    def test_good_grader_beats_humans_alone(self):
        r = ppi_pass_rate(simulate(sens=0.98, spec=0.98, n_items=3000, n_human=100, seed=9))
        self.assertTrue(r["grader_helps"])

    def test_bad_grader_does_not(self):
        r = ppi_pass_rate(simulate(sens=0.6, spec=0.55, n_items=3000, n_human=100, seed=9))
        self.assertFalse(r["grader_helps"])

    def test_interval_in_unit_range(self):
        r = ppi_pass_rate(simulate(true=0.97, n_items=200, n_human=30, seed=2))
        self.assertLessEqual(r["ci"][1], 1.0)
        self.assertLessEqual(r["human_only_ci"][1], 1.0)


class TestPlanning(unittest.TestCase):
    def test_classic_385(self):
        self.assertEqual(plan_sample_size(0.05), 385)

    def test_finite_population(self):
        self.assertLess(plan_sample_size(0.05, population=500), 385)

    def test_bad_margin(self):
        with self.assertRaises(ValueError):
            plan_sample_size(5)

    def test_kappa_planner_matches_simulation(self):
        # For kappa 0.7, p = 0.5, +/-0.1, simulation gives a 95% half-width of about 0.10 at n=196.
        self.assertTrue(180 <= plan_kappa_sample_size(0.7, 0.1, 0.5) <= 215)
        self.assertGreater(plan_kappa_sample_size(0.7, 0.05), plan_kappa_sample_size(0.7, 0.1))


if __name__ == "__main__":
    unittest.main()
