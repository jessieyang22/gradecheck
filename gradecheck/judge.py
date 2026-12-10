"""Optional LLM judge using the Claude API. Standard library only.

Set ANTHROPIC_API_KEY yourself. The model defaults to claude-opus-5-5 and can be
changed with GRADECHECK_MODEL or --model. Run it with --runs 3 or more so
`gradecheck diagnose` can measure how often the judge changes its mind.
"""

import json
import os
import re
import time
import urllib.error
import urllib.request

API_URL = "https://api.anthropic.com/v1/messages"
API_VERSION = "2023-06-01"
DEFAULT_MODEL = "claude-opus-5-5"

SYSTEM = ("You grade answers to questions against an answer key. Judge only whether the "
          "answer's final claim matches the key. Ignore style and length. Accept equivalent "
          "forms, such as 1.2B and 1,200 million, or 0.125 and 12.5%. If the key itself looks "
          "wrong, still grade against it, and say so in your reason.")

TEMPLATE = """Question:
{question}

Answer key:
{reference}

Answer to grade:
{answer}

{rubric}Reply with one JSON object and nothing else:
{{"verdict": "PASS" or "FAIL", "reason": "one sentence", "key_looks_wrong": true or false}}"""


class JudgeError(Exception):
    pass


def _post(prompt, model, api_key, max_tokens=300, opener=urllib.request.urlopen):
    body = json.dumps({"model": model, "max_tokens": max_tokens, "system": SYSTEM,
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    for attempt in range(3):
        req = urllib.request.Request(API_URL, data=body, method="POST", headers={
            "x-api-key": api_key, "anthropic-version": API_VERSION,
            "content-type": "application/json"})
        try:
            with opener(req, timeout=120) as resp:
                data = json.loads(resp.read().decode())
            return "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 529) and attempt < 2:
                time.sleep(2 * (attempt + 1))
                continue
            if e.code in (401, 403):
                raise JudgeError("The API rejected the key. Check ANTHROPIC_API_KEY.")
            if e.code == 404:
                raise JudgeError(f"Model '{model}' not found. Set GRADECHECK_MODEL or --model.")
            raise JudgeError(f"API error {e.code}")
        except urllib.error.URLError as e:
            raise JudgeError(f"Could not reach the API: {e.reason}")
    raise JudgeError("API kept returning busy errors")


def parse_verdict(text):
    """Pull PASS/FAIL out of the judge's reply. Returns (label, reason, key_flag)."""
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if m:
        try:
            d = json.loads(m.group(0))
            v = str(d.get("verdict", "")).strip().upper()
            if v in ("PASS", "FAIL"):
                return int(v == "PASS"), str(d.get("reason", "")), bool(d.get("key_looks_wrong", False))
        except json.JSONDecodeError:
            pass
    words = re.findall(r"\b(PASS|FAIL)\b", text.upper())
    if len(set(words)) == 1:
        return int(words[0] == "PASS"), text.strip()[:200], False
    return None, f"unparseable judge reply: {text.strip()[:120]}", False


def judge_rows(rows, runs=1, model=None, api_key=None, rubric=None, call=None, progress=None):
    """Grade each row with the LLM judge `runs` times.

    Writes row["grader"] (first run), row["grader_2"]... (repeat runs), row["judge_reason"],
    and row["judge_key_flag"]. `call(prompt)` can replace the API for testing.
    """
    model = model or os.environ.get("GRADECHECK_MODEL") or DEFAULT_MODEL
    if call is None:
        api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise JudgeError("Set ANTHROPIC_API_KEY to use the LLM judge.")

        def call(prompt):
            return _post(prompt, model, api_key)

    rub = f"Rubric:\n{rubric}\n\n" if rubric else ""
    failures = 0
    for i, r in enumerate(rows):
        prompt = TEMPLATE.format(question=r.get("question", ""), reference=r.get("reference", ""),
                                 answer=r.get("answer", ""), rubric=rub)
        verdicts, reasons, flags = [], [], []
        for _ in range(runs):
            label, reason, flag = parse_verdict(call(prompt))
            verdicts.append(label)
            reasons.append(reason)
            flags.append(flag)
        if any(v is None for v in verdicts):
            failures += 1
        r["grader"] = verdicts[0]
        for k, v in enumerate(verdicts[1:], start=2):
            r[f"grader_{k}"] = v
        r["grader_runs"] = [v for v in verdicts if v is not None]
        r["judge_reason"] = reasons[0]
        r["judge_key_flag"] = any(flags)
        r["judge_model"] = model
        if progress:
            progress(i + 1, len(rows))
    return {"rows": len(rows), "runs": runs, "model": model, "unparsed_rows": failures}
