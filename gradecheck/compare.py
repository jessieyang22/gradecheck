"""Is model A really better than model B on the same questions?"""

from .stats import bootstrap, mcnemar_exact, mean


def compare_models(rows, a, b, col="grader", confidence=0.95, n_boot=2000, seed=0):
    """Paired comparison on the questions both models answered.

    Uses McNemar's exact test for binary verdicts and a paired bootstrap CI for the
    difference in pass rate (a minus b).
    """
    va = {r["id"]: r[col] for r in rows if r["model"] == a and r.get(col) is not None}
    vb = {r["id"]: r[col] for r in rows if r["model"] == b and r.get(col) is not None}
    shared = sorted(set(va) & set(vb))
    if not shared:
        raise ValueError(f"models '{a}' and '{b}' share no graded questions")
    pairs = [(va[i], vb[i]) for i in shared]
    diff = mean(x - y for x, y in pairs)
    ci = bootstrap(lambda s: mean(x - y for x, y in s), [pairs], n_boot, confidence, seed)
    out = {
        "a": a, "b": b, "column": col, "n_shared": len(shared),
        "only_a": len(set(va) - set(vb)), "only_b": len(set(vb) - set(va)),
        "rate_a": mean(x for x, _ in pairs), "rate_b": mean(y for _, y in pairs),
        "difference": diff, "ci": ci, "confidence": confidence,
    }
    if all(x in (0, 1) and y in (0, 1) for x, y in pairs):
        a_only = sum(1 for x, y in pairs if x == 1 and y == 0)
        b_only = sum(1 for x, y in pairs if x == 0 and y == 1)
        out.update({"a_wins": a_only, "b_wins": b_only, "p_value": mcnemar_exact(a_only, b_only),
                    "test": "mcnemar_exact"})
    return out


def grader_flips_ranking(rows, a, b, grader_col="grader", human_col="human"):
    """On human-labeled rows, does the grader rank the two models the same way humans do?"""
    ids = {r["id"] for r in rows if r.get(human_col) is not None and r["model"] == a} & \
          {r["id"] for r in rows if r.get(human_col) is not None and r["model"] == b}
    if not ids:
        return None
    sub = [r for r in rows if r["id"] in ids and r.get(human_col) is not None and r.get(grader_col) is not None]
    g = compare_models(sub, a, b, grader_col, n_boot=200)
    h = compare_models(sub, a, b, human_col, n_boot=200)
    return {"n": len(ids), "grader_difference": g["difference"], "human_difference": h["difference"],
            "same_direction": (g["difference"] > 0) == (h["difference"] > 0) or g["difference"] == h["difference"]}
