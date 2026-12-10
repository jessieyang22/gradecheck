"""Estimate the true pass rate when the grader is imperfect.

You grade every answer with the automated grader, and a human checks a random
sample. These methods combine the two. The grader gives coverage, and the
human sample fixes its bias.

Both methods assume the human sample is a random draw from the same answers.
"""

import math

from .stats import bootstrap, mean, variance, wilson_interval, z_for


def _split(rows, grader_col, human_col, model=None):
    rows = [r for r in rows if r.get(grader_col) is not None and (model is None or r["model"] == model)]
    labeled = [r for r in rows if r.get(human_col) is not None]
    return rows, labeled


def _rg(p_obs, sens, spec):
    """Rogan-Gladen (1978) correction of an observed rate for test error."""
    denom = sens + spec - 1
    if denom <= 0:
        return float("nan")
    return min(1.0, max(0.0, (p_obs + spec - 1) / denom))


def corrected_pass_rate(rows, grader_col="grader", human_col="human", model=None,
                        confidence=0.95, n_boot=2000, seed=0, pooled=True):
    """Pass rate corrected for the grader's measured false passes and false fails.

    sensitivity and specificity come from the human-labeled rows. The observed rate
    comes from all graded rows. The CI resamples both, so it includes the
    uncertainty in the grader's error rates. With pooled=True (the default), the
    error rates come from all models' human labels, not only this model's.
    """
    graded, labeled = _split(rows, grader_col, human_col, model)
    if pooled:
        # grader error rates measured on every model's labeled rows. More stable, but
        # assumes the grader errs the same way on each model.
        _, labeled = _split(rows, grader_col, human_col, None)
    if not labeled:
        raise ValueError("need some rows with human labels")
    g_all = [r[grader_col] for r in graded]
    pairs = [(r[human_col], r[grader_col]) for r in labeled]

    def est(g_all_s, pairs_s):
        pos = [g for h, g in pairs_s if h == 1]
        neg = [g for h, g in pairs_s if h == 0]
        if not pos or not neg:
            return float("nan")
        sens = mean(pos)
        spec = 1 - mean(neg)
        return _rg(mean(g_all_s), sens, spec)

    point = est(g_all, pairs)
    lo, hi = bootstrap(est, [g_all, pairs], n_boot, confidence, seed)
    pos = [g for h, g in pairs if h == 1]
    neg = [g for h, g in pairs if h == 0]
    return {
        "method": "rogan-gladen",
        "model": model,
        "pooled_error_rates": pooled,
        "n_graded": len(g_all),
        "n_human": len(pairs),
        "n_human_this_model": len(_split(rows, grader_col, human_col, model)[1]),
        "grader_pass_rate": mean(g_all),
        "human_pass_rate_on_sample": mean(r[human_col] for r in _split(rows, grader_col, human_col, model)[1]) if _split(rows, grader_col, human_col, model)[1] else float("nan"),
        "sensitivity": mean(pos) if pos else float("nan"),
        "specificity": 1 - mean(neg) if neg else float("nan"),
        "corrected_pass_rate": point,
        "ci": (lo, hi),
        "confidence": confidence,
    }


def ppi_pass_rate(rows, grader_col="grader", human_col="human", model=None, confidence=0.95):
    """Prediction-powered estimate (Angelopoulos et al., Science 2023).

    estimate = grader mean on all rows + average (human - grader) on the labeled rows.
    The second term removes the grader's bias. The interval uses a normal approximation.
    """
    graded, labeled = _split(rows, grader_col, human_col, model)
    if not labeled:
        raise ValueError("need some rows with human labels")
    f_all = [float(r[grader_col]) for r in graded]
    rect = [float(r[human_col]) - float(r[grader_col]) for r in labeled]
    n, N = len(rect), len(f_all)
    theta = mean(f_all) + mean(rect)
    se = math.sqrt(variance(f_all) / N + variance(rect) / n)
    z = z_for(confidence)
    human_only = [float(r[human_col]) for r in labeled]
    binary = all(v in (0.0, 1.0) for v in human_only + f_all)
    if binary:
        human_ci = wilson_interval(int(sum(human_only)), n, confidence)
        lo, hi = max(0.0, theta - z * se), min(1.0, theta + z * se)
    else:
        se_h = math.sqrt(variance(human_only) / n)
        human_ci = (mean(human_only) - z * se_h, mean(human_only) + z * se_h)
        lo, hi = theta - z * se, theta + z * se
    return {
        "method": "ppi",
        "model": model,
        "n_graded": N,
        "n_human": n,
        "grader_pass_rate": mean(f_all),
        "estimate": theta,
        "ci": (lo, hi),
        "human_only_estimate": mean(human_only),
        "human_only_ci": human_ci,
        # the grader earns its keep only if it narrows the interval
        "grader_helps": (hi - lo) < (human_ci[1] - human_ci[0]),
        "confidence": confidence,
    }


def plan_sample_size(margin=0.05, expected=0.5, confidence=0.95, population=None):
    """Human labels needed to estimate a rate (pass rate or grader agreement) within +/- margin.

    Uses the normal approximation, with a finite population correction if population is given.
    expected=0.5 is the worst case.
    """
    if not 0 < margin < 1:
        raise ValueError("margin must be between 0 and 1, like 0.05 for 5 points")
    z = z_for(confidence)
    n0 = z * z * expected * (1 - expected) / (margin * margin)
    if population:
        n0 = n0 / (1 + (n0 - 1) / population)
    return math.ceil(n0)


def plan_kappa_sample_size(kappa=0.7, margin=0.1, pass_rate=0.5, confidence=0.95):
    """Rough human labels needed to pin Cohen's kappa within +/- margin for two binary raters.

    Uses the large-sample variance of kappa when both raters share the same pass rate
    (Fleiss, Cohen and Everitt 1969). Treat as a starting point.
    """
    p = pass_rate
    pe = p * p + (1 - p) * (1 - p)
    po = kappa * (1 - pe) + pe
    # each rater: P(pass) = p. Cells under agreement po.
    p11 = (po - (1 - 2 * p)) / 2 if po >= (1 - 2 * p) else p * p
    p11 = min(max(p11, 0.0), p)
    p00 = po - p11
    p10 = p01 = (1 - po) / 2
    cells = {(1, 1): p11, (0, 0): p00, (1, 0): p10, (0, 1): p01}
    marg = {1: p, 0: 1 - p}
    a = sum(cells[(i, i)] * (1 - (marg[i] + marg[i]) * (1 - kappa)) ** 2 for i in (0, 1))
    b = (1 - kappa) ** 2 * sum(cells[(i, j)] * (marg[i] + marg[j]) ** 2 for i in (0, 1) for j in (0, 1) if i != j)
    c = (kappa - pe * (1 - kappa)) ** 2
    var1 = max(a + b - c, 1e-9) / (1 - pe) ** 2
    z = z_for(confidence)
    return math.ceil(var1 * z * z / (margin * margin))
