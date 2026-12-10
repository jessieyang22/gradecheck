import unittest

from gradecheck.graders import GRADERS, grade_rows, numeric_match, parse_number, parse_numbers


class TestParse(unittest.TestCase):
    def test_formats(self):
        cases = {
            "$1.2B": 1.2e9, "1,234": 1234, "(3.4)": -3.4, "-5": -5, "−5": -5,
            "3.1 million": 3.1e6, "$40.67 billion": 40.67e9, "19.4x": 19.4, "0.2280": 0.228,
            "$5,106 million": 5.106e9, "250k": 250e3,
        }
        for text, want in cases.items():
            with self.subTest(text=text):
                self.assertAlmostEqual(parse_number(text)[0], want)

    def test_kinds(self):
        self.assertEqual(parse_number("12.5%"), (12.5, "percent"))
        self.assertEqual(parse_number("250 bps"), (250.0, "bps"))
        self.assertEqual(parse_number("40 percent"), (40.0, "percent"))

    def test_words_are_not_units(self):
        self.assertEqual(parse_number("5 meters"), (5.0, "plain"))
        self.assertEqual(parse_number("10 times"), (10.0, "plain"))

    def test_skips_labels_like_q3_and_fy2024(self):
        self.assertEqual(parse_numbers("Q3 revenue was $2B"), [(2e9, "plain")])
        self.assertEqual(parse_numbers("FY2024 margin"), [])

    def test_none(self):
        self.assertIsNone(parse_number("no numbers here"))


class TestNumericMatch(unittest.TestCase):
    def test_scale_equivalence(self):
        self.assertEqual(numeric_match("$4,120 million", "$4.12 billion"), 1)

    def test_percent_forms(self):
        self.assertEqual(numeric_match("22.8%", "0.2280"), 1)
        self.assertEqual(numeric_match("22.8%", "22.8 percent"), 1)
        self.assertEqual(numeric_match("1.5%", "150 bps"), 1)
        self.assertEqual(numeric_match("-0.3%", "-0.0030"), 1)

    def test_tolerance(self):
        self.assertEqual(numeric_match("100", "100.9"), 1)
        self.assertEqual(numeric_match("100", "102"), 0)
        self.assertEqual(numeric_match("100", "102", rel_tol=0.05), 1)
        self.assertEqual(numeric_match("0", "0.4", rel_tol=0, abs_tol=0.5), 1)

    def test_sign_matters(self):
        self.assertEqual(numeric_match("(3.4)", "3.4"), 0)

    def test_any_number_vs_last(self):
        ans = "Last year it was 12%, now 8%."
        self.assertEqual(numeric_match("12%", ans), 1)          # the known weakness
        self.assertEqual(numeric_match("12%", ans, any_number=False), 0)

    def test_unitless_key_mismatch(self):
        # a key of 5106 meaning millions does not match an answer in dollars
        self.assertEqual(numeric_match("5106", "$5,106 million"), 0)

    def test_reference_without_number(self):
        with self.assertRaises(ValueError):
            numeric_match("Paris", "Paris")


class TestTextGraders(unittest.TestCase):
    def test_text(self):
        self.assertEqual(GRADERS["exact"]("Paris", "Paris"), 1)
        self.assertEqual(GRADERS["exact"]("Paris", "paris"), 0)
        self.assertEqual(GRADERS["normalized"]("The Paris.", "paris"), 1)
        self.assertEqual(GRADERS["contains"]("Paris", "It is Paris, France"), 1)
        self.assertEqual(GRADERS["regex"](r"^\s*b\b", "B) blue"), 1)

    def test_grade_rows_records_errors(self):
        rows = [{"id": "1", "reference": "10", "answer": "10"}, {"id": "2", "reference": "n/a", "answer": "x"}]
        errs = grade_rows(rows, "numeric")
        self.assertEqual(rows[0]["grader"], 1)
        self.assertIsNone(rows[1]["grader"])
        self.assertEqual(errs[0][0], "2")


if __name__ == "__main__":
    unittest.main()
