# gradecheck

Most AI evals grade answers with a script or another model. Then they report the pass rate as if the grader were always right. gradecheck tests the grader first. It compares the grader with a sample of human labels. It then corrects your pass rates for the grader's mistakes and flags problems in the eval itself.

It's pure Python with no dependencies. Every method is a few dozen readable lines.

## What it answers

- **Can I trust my grader?** Agreement with humans, Cohen's kappa with a bootstrap interval, false passes and false fails, and whether the grader is harsher or more lenient than people. It breaks all of this down by task.
- **What's the real pass rate?** Two corrections that combine a cheap grader on every answer with a small human sample. Rogan-Gladen adjusts for the grader's measured error rates. Prediction-powered inference (PPI) adds back the grader's average error. Both come with intervals, and gradecheck tells you when the grader isn't helping at all.
- **Is the eval itself broken?** Duplicate questions, placeholder or conflicting answer keys, and questions every model fails even though humans passed an answer, which usually means a wrong key. It also catches a grader that flips its verdict across repeat runs, a grader that rewards long answers, and numeric keys with no unit.
- **Is model A really better than model B?** A paired comparison on shared questions, with McNemar's exact test. It warns when the grader and the humans rank the two models in opposite orders.
- **How many human labels do I need?** Sample sizes for a pass rate or for kappa at the precision you want.

## Install

```
git clone <this repo>
cd gradecheck
pip install -e .        # or skip this and run python3 -m gradecheck from the folder
```

Python 3.9 or newer.

## Quick start

The repo ships a made-up finance Q&A eval with planted problems.

```
python3 -m gradecheck report examples/finance_demo.jsonl -o report.md
```

See [examples/demo_report.md](examples/demo_report.md) for the output. On that file, gradecheck finds the following.

- A numeric grader that agrees with humans on 77% of answers, with kappa 0.40.
- Four answer keys written as bare numbers in millions. Every correct answer in billions fails against them.
- Wrong answers that pass because they mention the key's number in passing ("peers trade at 19.4x, while this company trades at 19.5x").
- A planted wrong key on q18 that every model fails.

## Your data

One row per answer. JSONL, JSON or CSV.

| Column | Needed | Meaning |
|---|---|---|
| `id` | yes | question id |
| `model` | for comparisons | which model answered |
| `task` | no | category, used for breakdowns |
| `question`, `reference`, `answer` | for some checks | the prompt, the answer key and the model's answer |
| `grader` | yes | automated verdict: pass/fail, 1/0 or a score |
| `human` | for calibration | a human verdict on the same answer, on any random subset of rows |
| `human_2`, ... | no | more human raters, for human-to-human agreement |
| `grader_2`, ... | no | repeat grader runs, for consistency |
| `error_type` | no | why an answer failed, tallied in the report |

Leave `human` blank on rows nobody checked. The corrections assume the checked rows are a random sample.

## Commands

```
gradecheck report    FILE [-o report.md]        everything below in one Markdown file
gradecheck calibrate FILE [--by task]           grader against humans
gradecheck estimate  FILE [--model NAME]        corrected pass rates
gradecheck diagnose  FILE [--strict]            problems in the eval (--strict exits 1 for CI)
gradecheck compare   FILE MODEL_A MODEL_B       paired test
gradecheck grade     FILE --method numeric -o OUT   rule grader: exact, normalized, contains, regex, numeric
gradecheck judge     FILE --runs 3 -o OUT       Claude as the grader (needs ANTHROPIC_API_KEY)
gradecheck plan      [--margin 0.05] [--kappa 0.7]  human labels needed
```

Add `--json` to most commands for machine-readable output.

The numeric grader reads finance-style numbers like `$1.2B`, `(3.4)`, `12.5%`, `250 bps` and `0.125` for 12.5%. By default it passes an answer if any number in it matches the key. That's lenient on purpose, and the diagnostics show you what it costs.

The `judge` command calls the Claude API with only the standard library. It defaults to `claude-opus-5-5`. Change that with `--model` or `GRADECHECK_MODEL`. Run it with `--runs 3` so `diagnose` can measure how often the judge changes its mind.

## As a library

```python
from gradecheck import load, calibrate, ppi_pass_rate, diagnose

rows = load("results.jsonl")
print(calibrate(rows)["overall"]["kappa"])
print(ppi_pass_rate(rows, model="model-a")["ci"])
for f in diagnose(rows):
    print(f["severity"], f["message"])
```

## How the numbers are checked

- Cohen's kappa (plain, linear and quadratic) matches scikit-learn to six decimals.
- Fleiss' kappa reproduces the 0.210 worked example from Fleiss (1971).
- The McNemar p-value matches SciPy's exact binomial test.
- Simulation tests check that both corrections recover a known pass rate. PPI's 95% interval covered the truth in 96% of 150 runs. The Rogan-Gladen bootstrap runs a little wide (99%).
- The kappa sample-size planner matches a 2,000-run simulation.

Run the tests with `python3 -m unittest discover -s tests`.

## Limits

- Rogan-Gladen gets unstable when the grader is close to a coin flip. Its interval then runs from 0% to 100%, which is the right answer to "what do we know?"
- By default the corrections pool the grader's error rates across models. That assumes the grader errs the same way on each model. Pass `pooled=False` in Python to measure each model separately, at the cost of wider intervals.
- Human labels are treated as the truth. Check human-to-human agreement first with a second rater on some rows.
- The length-bias check is a correlation, not proof.

## References

- Rogan and Gladen (1978), "Estimating prevalence from the results of a screening test," *American Journal of Epidemiology*.
- Angelopoulos et al. (2023), "Prediction-powered inference," *Science*.
- Fleiss, Cohen and Everitt (1969), "Large sample standard errors of kappa and weighted kappa," *Psychological Bulletin*.
- Anthropic, "Demystifying evals for AI agents," on calibrating model graders against human experts.

## License

MIT
