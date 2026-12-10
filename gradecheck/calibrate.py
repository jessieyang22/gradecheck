"""Compare an automated grader with human labels on the same answers."""

from collections import defaultdict

from .stats import (bootstrap, cohen_kappa, confusion, kappa_label, mean,
                    wilson_interval, fleiss_kappa)
from .data import is_binary


def _pairs(rows, grader_col="grader", human_col="human"):
    return [r for r in rows if r.get(grader_col) is not None and r.get(human_col) is not None]


def _binary_block(h, g, confidence, n_boot, seed):
    labels, cm = confusion(h, g, [0, 1])
    tp, fn, fp, tn = cm[(1, 1)], cm[(1, 0)], cm[(0, 1)], cm[(0, 0)]
    n = len(h)
    agree = tp + tn
    out = {
        "n": n,
        "agreement": agree / n,
        "agreement_ci": wilson_interval(agree, n, confidence),
        "confusion": {"human_pass_grader_pass": tp, "human_pass_grader_fail": fn,
                      "human_fail_grader_pass": fp, "human_fail_grader_fail": tn},
        # sensitivity: of answers humans passed, share the grader passed
        "sensitivity": tp / (tp + fn) if tp + fn else float("nan"),
        "sensitivity_ci": wilson_interval(tp, tp + fn, confidence) if tp + fn else (float("nan"),) * 2,
        # specificity: of answers humans failed, share the grader failed
        "specificity": tn / (tn + fp) if tn + fp else float("nan"),
        "specificity_ci": wilson_interval(tn, tn + fp, confidence) if tn + fp else (float("nan"),) * 2,
        "human_pass_rate": (tp + fn) / n,
        "grader_pass_rate": (tp + fp) / n,
        "false_pass": fp,
        "false_fail": fn,
    }
    out["leniency"] = out["grader_pass_rate"] - out["human_pass_rate"]
    pairs = list(zip(h, g))
    out["kappa"] = cohen_kappa(h, g)
    out["kappa_ci"] = bootstrap(lambda s: cohen_kappa([a for a, _ in s], [b for _, b in s]),
                                [pairs], n_boot, confidence, seed)
    out["kappa_label"] = kappa_label(out["kappa"])
    return out


def calibrate(rows, grader_col="grader", human_col="human", by="task",
              confidence=0.95, n_boot=2000, seed=0):
    """How well does the grader agree with humans?

    Returns a dict with overall numbers, a per-group breakdown, the disagreeing rows,
    and human-human agreement when rows carry more than one human label.
    """
    rows_p = _pairs(rows, grader_col, human_col)
    if not rows_p:
        raise ValueError(f"no rows have both '{grader_col}' and '{human_col}' labels")
    h = [r[human_col] for r in rows_p]
    g = [r[grader_col] for r in rows_p]
    binary = is_binary(h) and is_binary(g)
    result = {"binary": binary, "grader_col": grader_col, "human_col": human_col,
              "confidence": confidence}
    if binary:
        result["overall"] = _binary_block(h, g, confidence, n_boot, seed)
    else:
        diffs = [b - a for a, b in zip(h, g)]
        result["overall"] = {
            "n": len(h),
            "exact_agreement": mean(int(a == b) for a, b in zip(h, g)),
            "mean_difference": mean(diffs),
            "mean_abs_difference": mean(abs(d) for d in diffs),
            "weighted_kappa": cohen_kappa(h, g, weights="quadratic"),
        }
        result["overall"]["kappa_label"] = kappa_label(result["overall"]["weighted_kappa"])

    groups = defaultdict(list)
    for r in rows_p:
        groups[str(r.get(by, "all"))].append(r)
    result["by"] = by
    result["groups"] = {}
    if len(groups) > 1:
        for name, rs in sorted(groups.items()):
            hh = [r[human_col] for r in rs]
            gg = [r[grader_col] for r in rs]
            if binary:
                result["groups"][name] = _binary_block(hh, gg, confidence, max(200, n_boot // 5), seed)
            else:
                result["groups"][name] = {"n": len(hh), "exact_agreement": mean(int(a == b) for a, b in zip(hh, gg))}

    result["disagreements"] = [
        {"id": r["id"], "model": r["model"], "task": r["task"], "human": r[human_col],
         "grader": r[grader_col], "answer": r.get("answer", ""), "reference": r.get("reference", "")}
        for r in rows_p if r[human_col] != r[grader_col]
    ]

    multi = [r["humans"] for r in rows if len(r.get("humans", [])) >= 2]
    if multi:
        m = min(len(x) for x in multi)
        multi = [x[:m] for x in multi]
        result["human_agreement"] = {
            "items": len(multi), "raters": m,
            "fleiss_kappa": fleiss_kappa(multi),
            "unanimous_share": mean(int(len(set(x)) == 1) for x in multi),
        }
        result["human_agreement"]["kappa_label"] = kappa_label(result["human_agreement"]["fleiss_kappa"])
    return result
