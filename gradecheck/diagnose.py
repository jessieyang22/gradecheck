"""Find problems in the eval itself before you trust its scores.

Each check returns findings with a severity: "high" means a number in your report
is probably wrong, "medium" means look at it, "info" is context.
"""

import re
from collections import defaultdict

from .graders import normalize_text, parse_number
from .stats import mean, spearman


def _n(k, one, many):
    return f"{k} {one if k == 1 else many}"


def _f(check, severity, message, ids=None, **extra):
    d = {"check": check, "severity": severity, "message": message, "ids": sorted(set(ids or []))}
    d.update(extra)
    return d


def check_duplicates(rows):
    out = []
    seen = defaultdict(list)
    for r in rows:
        seen[(r["id"], r["model"])].append(r)
    dup_ids = [k[0] for k, v in seen.items() if len(v) > 1]
    if dup_ids:
        out.append(_f("duplicate_rows", "high",
                      f"{len(dup_ids)} question ids appear more than once for the same model. "
                      "Pass rates double count them.", dup_ids))
    by_q = defaultdict(set)
    for r in rows:
        q = normalize_text(r.get("question", ""))
        if q:
            by_q[q].add(r["id"])
    groups = [sorted(v) for v in by_q.values() if len(v) > 1]
    if groups:
        out.append(_f("duplicate_questions", "medium",
                      f"{_n(len(groups), 'question appears', 'questions appear')} under more than one id.",
                      [i for g in groups for i in g], groups=groups))
    return out


def check_references(rows):
    out = []
    by_id = {}
    for r in rows:
        by_id.setdefault(r["id"], r)
    missing = [i for i, r in by_id.items() if not str(r.get("reference", "")).strip()]
    if missing and len(missing) < len(by_id):
        out.append(_f("missing_reference", "high",
                      f"{len(missing)} questions have no answer key.", missing))
    placeholder = [i for i, r in by_id.items()
                   if re.search(r"\b(tbd|todo|xxx|fixme|\?\?\?)\b", str(r.get("reference", "")), re.I)]
    if placeholder:
        out.append(_f("placeholder_reference", "high",
                      f"{len(placeholder)} answer keys look like placeholders (TBD, TODO, ???).", placeholder))
    conflicting = defaultdict(set)
    for r in rows:
        if str(r.get("reference", "")).strip():
            conflicting[r["id"]].add(str(r["reference"]).strip())
    bad = [i for i, v in conflicting.items() if len(v) > 1]
    if bad:
        out.append(_f("conflicting_reference", "high",
                      f"{len(bad)} questions have different answer keys on different rows.", bad))
    return out


def check_task_extremes(rows, col="grader", min_models=2):
    """Questions every model fails often have a wrong key or a broken grader.

    Anthropic's eval guidance makes the same point about a 0% pass rate.
    """
    out = []
    by_id = defaultdict(list)
    for r in rows:
        if r.get(col) is not None:
            by_id[r["id"]].append(r[col])
    models = {r["model"] for r in rows}
    if len(models) < min_models:
        return out
    all_fail = [i for i, v in by_id.items() if len(v) >= min_models and all(x == 0 for x in v)]
    all_pass = [i for i, v in by_id.items() if len(v) >= min_models and all(x == 1 for x in v)]
    if all_fail:
        human_ok = sorted({r["id"] for r in rows if r["id"] in set(all_fail) and r.get("human") == 1})
        if human_ok:
            out.append(_f("key_or_grader_suspect", "high",
                          f"{_n(len(human_ok), 'question fails', 'questions fail')} for every model, yet humans "
                          "passed at least one answer. The key or the grader is likely wrong.", human_ok))
        rest = [i for i in all_fail if i not in human_ok]
        if rest:
            out.append(_f("every_model_fails", "medium",
                          f"{_n(len(rest), 'question fails', 'questions fail')} for every model. Check the key "
                          "and the grader on these first.", rest))
    if all_pass and len(all_pass) > 0.5 * len(by_id):
        out.append(_f("mostly_saturated", "info",
                      f"{len(all_pass)} of {len(by_id)} questions pass for every model. "
                      "They can't separate models.", all_pass))
    rates = defaultdict(list)
    for r in rows:
        if r.get(col) is not None:
            rates[r["task"]].append(r[col])
    for task, v in rates.items():
        if len(rates) > 1 and len(v) >= 5 and mean(v) in (0, 1):
            out.append(_f("task_rate_extreme", "medium",
                          f"Task '{task}' has a {mean(v):.0%} pass rate across {len(v)} answers.",
                          task=task))
    return out


def check_grader_consistency(rows):
    """Rows graded more than once (grader, grader_2, ...) should get the same verdict."""
    multi = [r for r in rows if len(r.get("grader_runs", [])) >= 2]
    if not multi:
        return []
    flips = [r["id"] for r in multi if len(set(r["grader_runs"])) > 1]
    share = len(flips) / len(multi)
    sev = "high" if share > 0.1 else "medium" if flips else "info"
    return [_f("grader_inconsistent", sev,
               f"The grader changed its verdict on {len(flips)} of {len(multi)} answers "
               f"({share:.0%}) across repeat runs.", flips, flip_share=share)]


def check_length_bias(rows, col="grader", human_col="human"):
    """Does the grader reward longer answers among answers humans scored the same?"""
    out = []
    rs = [r for r in rows if r.get(col) is not None and r.get("answer")]
    if len(rs) < 20:
        return out
    labeled = [r for r in rs if r.get(human_col) is not None]
    if len(labeled) >= 20:
        for hv in sorted({r[human_col] for r in labeled}):
            sub = [r for r in labeled if r[human_col] == hv]
            if len(sub) < 10 or len({r[col] for r in sub}) < 2:
                continue
            rho = spearman([len(str(r["answer"])) for r in sub], [r[col] for r in sub])
            if rho == rho and abs(rho) >= 0.3:
                out.append(_f("length_bias", "medium",
                              f"Among answers humans scored {hv}, the grader's verdict tracks answer "
                              f"length (Spearman {rho:+.2f}, n={len(sub)}).", rho=rho, human_value=hv))
    else:
        rho = spearman([len(str(r["answer"])) for r in rs], [r[col] for r in rs])
        if rho == rho and abs(rho) >= 0.4:
            out.append(_f("length_correlation", "info",
                          f"Grader verdicts correlate with answer length (Spearman {rho:+.2f}). "
                          "Without human labels this could be real quality or bias.", rho=rho))
    return out


def check_numeric_keys(rows):
    """Numeric answer keys without a unit or scale invite grading disputes."""
    by_id = {}
    for r in rows:
        by_id.setdefault(r["id"], r)
    bare = []
    for i, r in by_id.items():
        ref = str(r.get("reference", "")).strip()
        if re.fullmatch(r"[-+(]?\$?\d[\d,]*(\.\d+)?\)?", ref):
            v = parse_number(ref)
            if v and abs(v[0]) >= 1000:
                bare.append(i)
    if bare:
        return [_f("unitless_numeric_key", "info",
                   f"{len(bare)} answer keys are large bare numbers with no unit or scale "
                   "(millions? thousands?). A correct answer in other units may be marked wrong.", bare)]
    return []


def check_human_coverage(rows, human_col="human"):
    n = len(rows)
    k = sum(1 for r in rows if r.get(human_col) is not None)
    if k == 0:
        return [_f("no_human_labels", "high",
                   "No human labels. Nothing checks the grader, so its errors go straight into your scores.")]
    if k < 30:
        return [_f("few_human_labels", "medium",
                   f"Only {k} human labels. Agreement numbers will have wide intervals. "
                   "Run `gradecheck plan` to size the sample.")]
    return [_f("human_coverage", "info", f"{k} of {n} answers ({k / n:.0%}) have human labels.")]


CHECKS = [check_duplicates, check_references, check_task_extremes, check_grader_consistency,
          check_length_bias, check_numeric_keys, check_human_coverage]

_ORDER = {"high": 0, "medium": 1, "info": 2}


def diagnose(rows):
    findings = []
    for fn in CHECKS:
        findings.extend(fn(rows))
    findings.sort(key=lambda f: _ORDER[f["severity"]])
    return findings
