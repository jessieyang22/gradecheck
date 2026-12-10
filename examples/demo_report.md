# Demo: synthetic finance Q&A

97 answers to 49 questions from 2 model(s). Intervals are 95%.

## Bottom line

- The grader agrees with humans on 77.2% of 57 answers. Kappa is 0.40 (moderate).
- It passed 8 answers humans failed and failed 5 answers humans passed.
- It is more lenient than humans. Its pass rate is 5.3 percentage points higher.
- 1 high-severity problem(s) in the eval itself. See Diagnostics.

## Pass rates

| Model | Answers | Grader pass rate | Human pass rate | Corrected (Rogan-Gladen) | Corrected (PPI) |
|---|---|---|---|---|---|
| model-a | 49 | 79.6% | 89.3% (n=28) | 78.3% (17.9% to 100.0%) | 83.2% (66.4% to 99.9%) |
| model-b | 48 | 70.8% | 55.2% (n=29) | 55.1% (0.0% to 96.3%) | 57.0% (32.2% to 81.9%) |

The corrected columns adjust the grader's rate using the human sample. They assume the human sample is random. Rogan-Gladen corrects for the grader's measured error rates. PPI adds the grader's average error on the human sample back in.
For model-a, model-b, the PPI interval is no tighter than using the human labels alone. The grader isn't adding information there.

## Grader against humans

| Measure | Value | Interval |
|---|---|---|
| Agreement | 77.2% | 64.8% to 86.2% |
| Cohen's kappa | 0.40 | 0.11 to 0.66 |
| Catches real passes (sensitivity) | 87.8% | 74.5% to 94.7% |
| Catches real fails (specificity) | 50.0% | 28.0% to 72.0% |
| Grader pass rate minus human | 5.3% |  |

|  | Grader pass | Grader fail |
|---|---|---|
| Human pass | 36 | 5 |
| Human fail | 8 | 8 |

By task:

| Task | n | Agreement | Kappa | False passes | False fails |
|---|---|---|---|---|---|
| growth | 13 | 69.2% | 0.00 | 4 | 0 |
| lookup | 14 | 57.1% | 0.19 | 1 | 5 |
| margins | 17 | 94.1% | 0.77 | 1 | 0 |
| valuation | 13 | 84.6% | 0.65 | 2 | 0 |

Human raters agree with each other at Fleiss' kappa 0.80 (almost perfect) across 32 answers with 2 raters. The grader can't be expected to beat that.


## Model comparisons

| Pair | Shared questions | Difference (grader) | Interval | McNemar p | Note |
|---|---|---|---|---|---|
| model-a vs model-b | 48 | 8.3% | -6.2% to 22.9% | 0.388 |  |

Difference is the first model's pass rate minus the second's, on the same questions.

## Diagnostics

- **high**, key_or_grader_suspect. 4 questions fail for every model, yet humans passed at least one answer. The key or the grader is likely wrong. (ids q04, q16, q28, q40)
- **medium**, duplicate_questions. 1 question appears under more than one id. (ids q01, q49)
- **medium**, every_model_fails. 2 questions fail for every model. Check the key and the grader on these first. (ids q18, q48)
- **medium**, length_bias. Among answers humans scored 0, the grader's verdict tracks answer length (Spearman +0.75, n=16).
- **medium**, length_bias. Among answers humans scored 1, the grader's verdict tracks answer length (Spearman -0.30, n=41).
- **info**, mostly_saturated. 30 of 49 questions pass for every model. They can't separate models. (ids q01, q02, q03, q05, q06, q07, q08, q09, q11, q12, q15, q17 ...)
- **info**, unitless_numeric_key. 4 answer keys are large bare numbers with no unit or scale (millions? thousands?). A correct answer in other units may be marked wrong. (ids q04, q16, q28, q40)
- **info**, human_coverage. 57 of 97 answers (59%) have human labels.

## Where the grader and humans disagree (13)

| id | Model | Human | Grader | Key | Answer |
|---|---|---|---|---|---|
| q02 | model-b | 0 | 1 | -0.3% | Last year it was -0.3%, and this year it moved to -2.3%. |
| q03 | model-b | 0 | 1 | 19.4x | Peers trade at 19.4x, while this company trades at 19.5x. |
| q04 | model-b | 1 | 0 | 5106 | $5,106 million |
| q07 | model-b | 0 | 1 | 7.9x | Peers trade at 7.9x, while this company trades at 8.3x. |
| q16 | model-a | 1 | 0 | 40670 | $40.67 billion |
| q16 | model-b | 1 | 0 | 40670 | $40,670 million |
| q26 | model-b | 0 | 1 | 22.7% | Last year it was 22.7%, and this year it moved to 24.1%. |
| q28 | model-a | 1 | 0 | 41082 | $41.08 billion |
| q33 | model-b | 0 | 1 | 58.3% | Last year it was 58.3%, and this year it moved to 77.8%. |
| q36 | model-a | 0 | 1 | $45,500 million | Revenue was $63,699 million, up from $45,500 million. |
| q40 | model-b | 1 | 0 | 17613 | $17.61 billion |
| q42 | model-b | 0 | 1 | 22.8% | Last year it was 22.8%, and this year it moved to 28.2%. |
| q46 | model-b | 0 | 1 | 13.8% | 13.9% |

## Error types

| Error type | Count | Share |
|---|---|---|
| wrong period | 6 | 37.5% |
| wrong line item | 5 | 31.2% |
| unit or scale slip | 4 | 25.0% |
| calculation error | 1 | 6.2% |

