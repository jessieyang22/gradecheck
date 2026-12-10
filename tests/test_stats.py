import random
import unittest

from gradecheck.stats import (bootstrap, cohen_kappa, fleiss_kappa, kappa_label, mcnemar_exact,
                              spearman, wilson_interval)


class TestKappa(unittest.TestCase):
    # Reference values computed with sklearn.metrics.cohen_kappa_score.
    def setUp(self):
        rng = random.Random(1)
        self.a = [rng.randint(0, 3) for _ in range(60)]
        self.b = [x if rng.random() < .6 else rng.randint(0, 3) for x in self.a]

    def test_unweighted_matches_sklearn(self):
        self.assertAlmostEqual(cohen_kappa(self.a, self.b), 0.641121, places=5)

    def test_quadratic_matches_sklearn(self):
        self.assertAlmostEqual(cohen_kappa(self.a, self.b, "quadratic"), 0.641176, places=5)

    def test_linear_matches_sklearn(self):
        self.assertAlmostEqual(cohen_kappa(self.a, self.b, "linear"), 0.635831, places=5)

    def test_perfect_and_chance(self):
        self.assertEqual(cohen_kappa([0, 1, 1, 0], [0, 1, 1, 0]), 1.0)
        self.assertAlmostEqual(cohen_kappa([0, 0, 1, 1], [0, 1, 0, 1]), 0.0)

    def test_length_mismatch(self):
        with self.assertRaises(ValueError):
            cohen_kappa([0, 1], [0])

    def test_one_label_everywhere(self):
        self.assertEqual(cohen_kappa([1, 1, 1], [1, 1, 1]), 1.0)

    def test_labels(self):
        self.assertEqual(kappa_label(0.9), "almost perfect")
        self.assertEqual(kappa_label(-0.1), "worse than chance")
        self.assertEqual(kappa_label(0.5), "moderate")


class TestFleiss(unittest.TestCase):
    def test_fleiss_1971_example(self):
        # The standard worked example: 10 items, 14 raters, 5 categories, kappa 0.210.
        tab = [[0, 0, 0, 0, 14], [0, 2, 6, 4, 2], [0, 0, 3, 5, 6], [0, 3, 9, 2, 0], [2, 2, 8, 1, 1],
               [7, 7, 0, 0, 0], [3, 2, 6, 3, 0], [2, 5, 3, 2, 2], [6, 5, 2, 1, 0], [0, 2, 2, 3, 7]]
        items = [[c for c, k in enumerate(row) for _ in range(k)] for row in tab]
        self.assertAlmostEqual(fleiss_kappa(items), 0.210, places=3)

    def test_uneven_raters(self):
        with self.assertRaises(ValueError):
            fleiss_kappa([[0, 1], [0, 1, 1]])


class TestTests(unittest.TestCase):
    def test_mcnemar_matches_scipy_binomtest(self):
        self.assertAlmostEqual(mcnemar_exact(3, 11), 0.057373046875)
        self.assertEqual(mcnemar_exact(0, 0), 1.0)
        self.assertEqual(mcnemar_exact(5, 5), 1.0)

    def test_wilson(self):
        lo, hi = wilson_interval(0, 10)
        self.assertAlmostEqual(lo, 0.0, places=12)
        self.assertAlmostEqual(hi, 0.2775, places=3)
        lo, hi = wilson_interval(50, 100)
        self.assertAlmostEqual(lo, 0.4038, places=3)
        self.assertAlmostEqual(hi, 0.5962, places=3)

    def test_spearman_ties(self):
        self.assertAlmostEqual(spearman([1, 2, 3, 4], [10, 20, 30, 40]), 1.0)
        self.assertAlmostEqual(spearman([1, 2, 2, 3], [3, 2, 2, 1]), -1.0)

    def test_bootstrap_brackets_mean(self):
        xs = [i % 2 for i in range(200)]
        lo, hi = bootstrap(lambda s: sum(s) / len(s), [xs], n_boot=500, seed=1)
        self.assertLess(lo, 0.5)
        self.assertGreater(hi, 0.5)

    def test_bootstrap_deterministic(self):
        xs = list(range(30))
        f = lambda s: sum(s) / len(s)  # noqa: E731
        self.assertEqual(bootstrap(f, [xs], 200, seed=4), bootstrap(f, [xs], 200, seed=4))


if __name__ == "__main__":
    unittest.main()
