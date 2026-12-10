import contextlib
import io
import json
import os
import tempfile
import unittest

from gradecheck.cli import main
from gradecheck.judge import JudgeError, judge_rows, parse_verdict

DEMO = os.path.join(os.path.dirname(__file__), "..", "examples", "finance_demo.jsonl")


def run(*args):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        main(list(args))
    return buf.getvalue()


class TestCLI(unittest.TestCase):
    def test_report(self):
        out = run("report", DEMO, "--boot", "200")
        for heading in ("## Bottom line", "## Pass rates", "## Grader against humans", "## Diagnostics"):
            self.assertIn(heading, out)
        self.assertNotIn("—", out)  # no em dashes in generated text

    def test_json_outputs_parse(self):
        for cmd in (["calibrate", DEMO], ["estimate", DEMO], ["diagnose", DEMO],
                    ["compare", DEMO, "model-a", "model-b"]):
            json.loads(run(*cmd, "--json", "--boot", "100"))

    def test_plan(self):
        self.assertIn("385", run("plan"))

    def test_grade_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "g.jsonl")
            run("grade", DEMO, "--method", "numeric", "--column", "grader_2", "-o", out)
            with open(out) as fh:
                rows = [json.loads(x) for x in fh]
            self.assertEqual(len(rows), 97)
            self.assertTrue(all(r["grader_2"] == r["grader"] for r in rows))

    def test_strict_exit(self):
        with self.assertRaises(SystemExit) as cm:
            run("diagnose", DEMO, "--strict")
        self.assertEqual(cm.exception.code, 1)

    def test_missing_file(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as cm:
            run("diagnose", "/no/such/file.jsonl")
        self.assertEqual(cm.exception.code, 2)


class TestJudge(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_verdict('{"verdict": "PASS", "reason": "ok", "key_looks_wrong": false}'),
                         (1, "ok", False))
        self.assertEqual(parse_verdict('Sure.\n{"verdict":"fail","reason":"off","key_looks_wrong":true}')[0], 0)
        self.assertEqual(parse_verdict("FAIL because the number is wrong")[0], 0)
        self.assertIsNone(parse_verdict("PASS or FAIL, hard to say")[0])

    def test_runs_and_flips(self):
        replies = iter(['{"verdict":"PASS"}', '{"verdict":"FAIL"}', '{"verdict":"PASS"}'] * 2)
        rows = [{"id": "1", "question": "q", "reference": "1", "answer": "1"},
                {"id": "2", "question": "q", "reference": "1", "answer": "2"}]
        info = judge_rows(rows, runs=3, call=lambda p: next(replies))
        self.assertEqual(info["runs"], 3)
        self.assertEqual(rows[0]["grader"], 1)
        self.assertEqual(rows[0]["grader_2"], 0)
        self.assertEqual(rows[0]["grader_runs"], [1, 0, 1])

    def test_prompt_contains_fields(self):
        seen = []
        judge_rows([{"id": "1", "question": "QQ", "reference": "RR", "answer": "AA"}], runs=1,
                   rubric="be strict", call=lambda p: seen.append(p) or '{"verdict":"PASS"}')
        for s in ("QQ", "RR", "AA", "be strict"):
            self.assertIn(s, seen[0])

    def test_needs_key(self):
        old = os.environ.pop("ANTHROPIC_API_KEY", None)
        try:
            with self.assertRaises(JudgeError):
                judge_rows([{"id": "1"}])
        finally:
            if old is not None:
                os.environ["ANTHROPIC_API_KEY"] = old


if __name__ == "__main__":
    unittest.main()
