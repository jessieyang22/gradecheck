"""Load eval results from JSONL or CSV.

One row is one model answer to one question. Recognised columns:

  id          question id (required)
  task        category or task name (optional, used for breakdowns)
  model       which model or system answered (optional, default "model")
  question    the prompt
  reference   the answer key
  answer      the model's answer
  grader      the automated grader's verdict (pass/fail, 1/0, or a score)
  human       a human expert's verdict on the same answer
  human_2...  extra human raters (any column starting with "human_")
  grader_2... repeat runs of the grader (any column starting with "grader_")
  error_type  why the answer failed, if someone tagged it

Column names are matched case-insensitively. Extra columns are kept.
"""

import csv
import json
import os

_PASS = {"pass", "passed", "correct", "yes", "y", "true", "t", "right", "1", "ok"}
_FAIL = {"fail", "failed", "incorrect", "no", "n", "false", "f", "wrong", "0"}


def to_label(v):
    """Turn a verdict into 1, 0, a number, or None for missing."""
    if v is None:
        return None
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, (int, float)):
        return int(v) if float(v).is_integer() else float(v)
    s = str(v).strip().lower()
    if s in ("", "na", "n/a", "none", "null", "?", "skip"):
        return None
    if s in _PASS:
        return 1
    if s in _FAIL:
        return 0
    try:
        f = float(s)
    except ValueError:
        raise ValueError(f"can't read verdict {v!r}. Use pass/fail, 1/0 or a number.")
    return int(f) if f.is_integer() else f


def _norm_row(raw, i):
    row = {str(k).strip().lower(): v for k, v in raw.items() if k is not None}
    row.setdefault("id", str(i + 1))
    row["id"] = str(row["id"])
    row["model"] = str(row.get("model") or "model")
    row["task"] = str(row.get("task") or "all")
    for key in list(row):
        if key == "grader" or key == "human" or key.startswith("grader_") or key.startswith("human_"):
            row[key] = to_label(row[key])
    row["humans"] = [row[k] for k in sorted(row) if (k == "human" or k.startswith("human_")) and row[k] is not None]
    runs = [row[k] for k in sorted(row) if (k == "grader" or k.startswith("grader_")) and row[k] is not None]
    row["grader_runs"] = runs
    return row


def load(path):
    """Read a .jsonl, .json or .csv file into a list of normalised row dicts."""
    ext = os.path.splitext(path)[1].lower()
    with open(path, newline="", encoding="utf-8") as fh:
        if ext == ".csv":
            raws = list(csv.DictReader(fh))
        elif ext == ".json":
            raws = json.load(fh)
        else:
            raws = [json.loads(line) for line in fh if line.strip()]
    return [_norm_row(r, i) for i, r in enumerate(raws)]


def save_jsonl(rows, path):
    skip = {"humans", "grader_runs"}
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps({k: v for k, v in r.items() if k not in skip}) + "\n")


def is_binary(values):
    return all(v in (0, 1) for v in values if v is not None)
