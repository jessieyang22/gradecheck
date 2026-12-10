"""Build the synthetic demo file examples/finance_demo.jsonl.

Everything here is made up. The companies are fictional and the numbers are random.
The point is to show the kinds of grader mistakes gradecheck catches:
  - a key written as a bare number in millions, so a right answer in billions fails
  - a wrong answer that mentions the key's number in passing, so it passes
  - one answer key that is simply wrong, so every model fails that question
Run: python3 examples/make_demo.py
"""

import json
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from gradecheck.graders import numeric_match  # noqa: E402

rng = random.Random(7)
COMPANIES = ["Northwind Tools", "Bluegate Foods", "Larkspur Health", "Halden Freight", "Corvid Software",
             "Pinecrest Retail", "Ostrava Metals", "Tidewater Power", "Quillon Media", "Ferro Labs"]
TASKS = ["margins", "growth", "valuation", "lookup"]
MODELS = {"model-a": 0.78, "model-b": 0.66}


def make_question(i):
    co = COMPANIES[i % len(COMPANIES)]
    task = TASKS[i % len(TASKS)]
    year = 2019 + (i // len(COMPANIES)) % 7
    if task == "margins":
        v = round(rng.uniform(8, 60), 1)
        return task, f"What was the FY{year} gross margin for {co}?", f"{v}%", ("pct", v)
    if task == "growth":
        v = round(rng.uniform(-10, 35), 1)
        return task, f"How much did revenue grow year over year in FY{year} for {co}?", f"{v}%", ("pct", v)
    if task == "valuation":
        v = round(rng.uniform(6, 30), 1)
        return task, f"What EV/EBITDA multiple does {co} trade at on FY{year} EBITDA?", f"{v}x", ("plain", v)
    v = rng.randint(1200, 48000)
    unitless = i % 3 == 0
    ref = f"{v}" if unitless else f"${v:,} million"
    return task, f"What was total revenue in FY{year} for {co}?", ref, ("mil", v)


def right_answer(kind, v):
    if kind == "pct":
        return rng.choice([f"It was {v}%.", f"{v}%", f"About {v:.1f} percent.", f"{v / 100:.4f}"])
    if kind == "plain":
        return rng.choice([f"{v}x", f"Roughly {v} times EBITDA."])
    return rng.choice([f"${v / 1000:.2f} billion", f"${v:,} million", f"Revenue was ${v / 1000:.1f}B."])


def wrong_answer(kind, v, sneaky):
    w = round(v * rng.choice([0.8, 0.9, 1.15, 1.3]) + rng.choice([-2, 2]), 1)
    if kind == "pct":
        if sneaky:
            return f"Last year it was {v}%, and this year it moved to {w}%."
        return f"{w}%"
    if kind == "plain":
        if sneaky:
            return f"Peers trade at {v}x, while this company trades at {w}x."
        return f"{w}x"
    w = int(v * rng.choice([0.7, 1.4]))
    if sneaky:
        return f"Revenue was ${w:,} million, up from ${v:,} million."
    return f"${w:,} million"


rows = []
for i in range(48):
    task, q, ref, (kind, v) = make_question(i)
    qid = f"q{i + 1:02d}"
    broken_key = i == 17
    if broken_key:
        ref = ref.replace(str(v), str(round(v * 10, 1)), 1)
    for model, skill in MODELS.items():
        correct = rng.random() < skill
        sneaky = (not correct) and rng.random() < 0.3
        ans = right_answer(kind, v) if correct else wrong_answer(kind, v, sneaky)
        human = int(correct)  # humans grade against the true value, even on the bad key
        row = {"id": qid, "task": task, "model": model, "question": q, "reference": ref, "answer": ans}
        row["grader"] = numeric_match(ref, ans)
        if rng.random() < 0.6:
            row["human"] = human
            if rng.random() < 0.5:
                row["human_2"] = human if rng.random() < 0.92 else 1 - human
        if not correct and "human" in row:
            row["error_type"] = "unit or scale slip" if kind == "mil" else rng.choice(
                ["wrong period", "calculation error", "wrong line item"])
        rows.append(row)

# a duplicate question under a new id
dup = dict(rows[0])
dup["id"] = "q49"
rows.append(dup)

out = os.path.join(os.path.dirname(__file__), "finance_demo.jsonl")
with open(out, "w", encoding="utf-8") as fh:
    for r in rows:
        fh.write(json.dumps(r) + "\n")
print(f"wrote {len(rows)} rows to {out}")
