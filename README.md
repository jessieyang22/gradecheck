# gradecheck

Most AI evals let a script or another model grade the answers. They then report the pass rate as if the grader never made a mistake. I built gradecheck to test the grader first. It compares the grader with a sample of human labels, corrects your pass rates for the grader's mistakes, and flags problems in the eval itself.

It's pure Python with no dependencies. Every method fits in a few dozen readable lines.

## What it checks

- **Whether you can trust the grader.** It measures how often the grader agrees with humans, with Cohen's kappa and a bootstrap interval. It counts false passes and false fails. It shows whether the grader is harsher or more lenient than people, with every number split by task.
- **What the real pass rate is.** Two corrections combine a cheap grader on every answer with a small human sample. Rogan-Gladen adjusts for the grader's measured error rates. Prediction-powered inference (PPI) adds back the grader's average error. Each comes with an interval, and gradecheck tells you when the grader adds nothing over the human labels alone.
- **Whether the eval itself is broken.** It finds duplicate questions, placeholder answer keys, and keys that conflict across rows. It flags any question that every model fails even though a human passed one of the answers, since that usually means a wrong key. It also catches a grader that changes its verdict across repeat runs, a grader that rewards long answers, and numeric keys with no unit.
- **Whether model A really beats model B.** It runs a paired comparison on shared questions with McNemar's exact test. It warns you when the grader and the humans rank the two models in opposite orders.

## Install

```
git clone https://github.com/jessieyang22/gradecheck
cd gradecheck
pip install -e .
```

You can also skip the install and run `python3 -m gradecheck` from the folder. It needs Python 3.10 or newer.

## Quick start

The repo comes with a fictional finance Q&A eval that has problems planted in it.

```
python3 -m gradecheck report examples/finance_demo.jsonl -o report.md
```

The output is in [examples/demo_report.md](examples/demo_report.md). Here's what gradecheck found in that file.

- The numeric grader agrees with humans on 77% of answers, with a kappa of 0.40.
- Four answer keys are bare numbers in millions, so every correct answer written in billions fails against them.
- Some wrong answers pass because they mention the key's number in passing. One says "peers trade at 19.4x, while this company trades at 19.5x."
- Every model fails q18, which has a planted wrong key.

## Your data

Use one row per answer, in JSONL, JSON, or CSV.

| Column | Needed | Meaning |
|---|---|---|
| `id` | yes | question id |
| `model` | for comparisons | which model answered |
| `task` | no | category, used for breakdowns |
| `question`, `reference`, `answer` | for some checks | the prompt, the answer key, and the model's answer |
| `grader` | yes | automated verdict, as pass/fail, 1/0, or a score |
| `human` | for calibration | a human verdict on the same answer, on any random subset of rows |
| `human_2`, ... | no | more human raters, for human-to-human agreement |
| `grader_2`, ... | no | repeat grader runs, for consistency |
| `error_type` | no | why an answer failed, tallied in the report |

Leave `human` blank on rows nobody checked. The corrections assume the checked rows are a random sample.

## Commands

```
gradecheck report    FILE [-o report.md]            every check in one Markdown file
gradecheck calibrate FILE [--by task]               grader against humans
gradecheck estimate  FILE [--model NAME]            corrected pass rates
gradecheck diagnose  FILE [--strict]                problems in the eval (--strict exits 1 for CI)
gradecheck compare   FILE MODEL_A MODEL_B           paired test
gradecheck grade     FILE --method numeric -o OUT   rule grader: exact, normalized, contains, regex, numeric
gradecheck judge     FILE --runs 3 -o OUT           Claude as the grader (needs ANTHROPIC_API_KEY)
gradecheck plan      [--margin 0.05] [--kappa 0.7]  human labels needed
```

Most commands take `--json` for machine-readable output.

The numeric grader reads finance-style numbers like `$1.2B`, `(3.4)`, `12.5%`, `250 bps`, and `0.125` for 12.5%. By default it passes an answer if any number in it matches the key. I left it lenient on purpose so the diagnostics can show what that costs.

The `judge` command calls the Claude API using only the standard library. It defaults to `claude-opus-5-5`, which you can change with `--model` or `GRADECHECK_MODEL`. Run it with `--runs 3` so `diagnose` can measure how often the judge changes its mind.

The `plan` command tells you how many human labels to collect. Pinning a pass rate within 5 points takes about 385.

## As a library

```python
from gradecheck import load, calibrate, ppi_pass_rate, diagnose

rows = load("results.jsonl")
print(calibrate(rows)["overall"]["kappa"])
print(ppi_pass_rate(rows, model="model-a")["ci"])
for f in diagnose(rows):
    print(f["severity"], f["message"])
```

## How I checked the math

- Cohen's kappa matches scikit-learn to six decimals, in its plain, linear, and quadratic forms.
- Fleiss' kappa reproduces the 0.210 worked example from Fleiss (1971). The McNemar p-value matches SciPy's exact binomial test.
- I simulated graders with known error rates, and both corrections recovered the true pass rate on average. PPI's 95% interval covered the truth in 96% of 150 runs, while the Rogan-Gladen interval ran a little wide at 99%.
- The kappa sample-size planner matches a 2,000-run simulation.

Run the 66 tests with `python3 -m unittest discover -s tests`.

## Limits

- Rogan-Gladen gets unstable when the grader is close to a coin flip. Its interval then runs from 0% to 100%, which is an accurate picture of how little you know.
- The corrections pool the grader's error rates across models by default. That assumes the grader errs the same way on each model. Pass `pooled=False` in Python to measure each model on its own, at the cost of wider intervals.
- gradecheck treats human labels as the truth. Put a second rater on some rows to see how much the humans agree with each other.
- The length-bias check measures a correlation. Read the flagged answers before you blame the grader.

## References

- Rogan and Gladen (1978), "Estimating prevalence from the results of a screening test," *American Journal of Epidemiology*.
- Angelopoulos et al. (2023), "Prediction-powered inference," *Science*.
- Fleiss, Cohen, and Everitt (1969), "Large sample standard errors of kappa and weighted kappa," *Psychological Bulletin*.
- Anthropic, "Demystifying evals for AI agents," on calibrating model graders against human experts.

## License

MIT
