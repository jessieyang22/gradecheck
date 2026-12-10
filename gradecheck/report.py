"""Write a plain Markdown report covering every check."""

from itertools import combinations

from .calibrate import calibrate
from .compare import compare_models, grader_flips_ranking
from .diagnose import diagnose
from .estimate import corrected_pass_rate, ppi_pass_rate
from .stats import mean


def pct(x, d=1):
    return "n/a" if x is None or x != x else f"{x * 100:.{d}f}%"


def ci_pct(ci, d=1):
    return f"{pct(ci[0], d)} to {pct(ci[1], d)}"


def num(x, d=2):
    return "n/a" if x is None or x != x else f"{x:.{d}f}"


def _table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def build_report(rows, title="Eval check", confidence=0.95, n_boot=2000, seed=0, max_disagreements=15):
    lines = [f"# {title}", ""]
    models = sorted({r["model"] for r in rows})
    has_grader = any(r.get("grader") is not None for r in rows)
    has_human = any(r.get("human") is not None for r in rows)
    n_q = len({r["id"] for r in rows})
    lines.append(f"{len(rows)} answers to {n_q} questions from {len(models)} model(s). "
                 f"Intervals are {int(confidence * 100)}%.")
    lines.append("")

    cal = None
    if has_grader and has_human:
        cal = calibrate(rows, confidence=confidence, n_boot=n_boot, seed=seed)
    findings = diagnose(rows)

    lines += ["## Bottom line", ""]
    bullets = []
    if cal and cal["binary"]:
        o = cal["overall"]
        bullets.append(f"The grader agrees with humans on {pct(o['agreement'])} of {o['n']} answers. "
                       f"Kappa is {num(o['kappa'])} ({o['kappa_label']}).")
        if o["false_pass"] or o["false_fail"]:
            bullets.append(f"It passed {o['false_pass']} answers humans failed and failed "
                           f"{o['false_fail']} answers humans passed.")
        if abs(o["leniency"]) >= 0.03:
            word = "more lenient" if o["leniency"] > 0 else "harsher"
            bullets.append(f"It is {word} than humans. Its pass rate is {abs(o['leniency']) * 100:.1f} percentage points "
                           f"{'higher' if o['leniency'] > 0 else 'lower'}.")
    elif not has_human:
        bullets.append("There are no human labels, so the grader's accuracy is unknown.")
    highs = [f for f in findings if f["severity"] == "high"]
    if highs:
        bullets.append(f"{len(highs)} high-severity problem(s) in the eval itself. See Diagnostics.")
    lines += [f"- {b}" for b in bullets] or ["- Nothing to flag."]
    lines.append("")

    lines += ["## Pass rates", ""]
    prow, no_help = [], []
    for m in models:
        rs = [r for r in rows if r["model"] == m]
        g = [r["grader"] for r in rs if r.get("grader") is not None]
        h = [r["human"] for r in rs if r.get("human") is not None]
        corr, ppi = "n/a", "n/a"
        if g and h and cal and cal["binary"]:
            try:
                c = corrected_pass_rate(rows, model=m, confidence=confidence, n_boot=n_boot, seed=seed)
                corr = f"{pct(c['corrected_pass_rate'])} ({ci_pct(c['ci'])})"
            except ValueError:
                pass
            p = ppi_pass_rate(rows, model=m, confidence=confidence)
            ppi = f"{pct(p['estimate'])} ({ci_pct(p['ci'])})"
            if not p["grader_helps"]:
                no_help.append(m)
        prow.append([m, len(rs), pct(mean(g)) if g else "n/a", f"{pct(mean(h)) if h else 'n/a'} (n={len(h)})",
                     corr, ppi])
    lines.append(_table(["Model", "Answers", "Grader pass rate", "Human pass rate", "Corrected (Rogan-Gladen)",
                         "Corrected (PPI)"], prow))
    lines += ["", "The corrected columns adjust the grader's rate using the human sample. They assume the "
              "human sample is random. Rogan-Gladen corrects for the grader's measured error rates. "
              "PPI adds the grader's average error on the human sample back in."]
    if no_help:
        lines.append(f"For {', '.join(no_help)}, the PPI interval is no tighter than using the human labels "
                     "alone. The grader isn't adding information there.")
    lines.append("")

    if cal:
        lines += ["## Grader against humans", ""]
        o = cal["overall"]
        if cal["binary"]:
            lines.append(_table(["Measure", "Value", "Interval"], [
                ["Agreement", pct(o["agreement"]), ci_pct(o["agreement_ci"])],
                ["Cohen's kappa", num(o["kappa"]), f"{num(o['kappa_ci'][0])} to {num(o['kappa_ci'][1])}"],
                ["Catches real passes (sensitivity)", pct(o["sensitivity"]), ci_pct(o["sensitivity_ci"])],
                ["Catches real fails (specificity)", pct(o["specificity"]), ci_pct(o["specificity_ci"])],
                ["Grader pass rate minus human", pct(o["leniency"]), ""],
            ]))
            c = o["confusion"]
            lines += ["", _table(["", "Grader pass", "Grader fail"], [
                ["Human pass", c["human_pass_grader_pass"], c["human_pass_grader_fail"]],
                ["Human fail", c["human_fail_grader_pass"], c["human_fail_grader_fail"]]])]
        else:
            lines.append(_table(["Measure", "Value"], [
                ["Exact agreement", pct(o["exact_agreement"])],
                ["Mean grader minus human", num(o["mean_difference"])],
                ["Mean absolute difference", num(o["mean_abs_difference"])],
                ["Weighted kappa (quadratic)", num(o["weighted_kappa"])]]))
        if cal["groups"]:
            lines += ["", f"By {cal['by']}:", ""]
            grows = []
            for name, gq in cal["groups"].items():
                if cal["binary"]:
                    grows.append([name, gq["n"], pct(gq["agreement"]), num(gq["kappa"]),
                                  gq["false_pass"], gq["false_fail"]])
                else:
                    grows.append([name, gq["n"], pct(gq["exact_agreement"]), "", "", ""])
            lines.append(_table([cal["by"].capitalize(), "n", "Agreement", "Kappa", "False passes",
                                 "False fails"], grows))
        if "human_agreement" in cal:
            ha = cal["human_agreement"]
            lines += ["", f"Human raters agree with each other at Fleiss' kappa {num(ha['fleiss_kappa'])} "
                      f"({ha['kappa_label']}) across {ha['items']} answers with {ha['raters']} raters. "
                      "The grader can't be expected to beat that.", ""]
        lines.append("")

    if len(models) > 1:
        lines += ["## Model comparisons", ""]
        crow = []
        col = "grader" if has_grader else "human"
        for a, b in combinations(models, 2):
            try:
                c = compare_models(rows, a, b, col=col, confidence=confidence, n_boot=n_boot, seed=seed)
            except ValueError:
                continue
            flip = grader_flips_ranking(rows, a, b) if has_grader and has_human else None
            note = ""
            if flip and not flip["same_direction"]:
                note = "Humans rank these the other way"
            crow.append([f"{a} vs {b}", c["n_shared"], pct(c["difference"]), ci_pct(c["ci"]),
                         num(c.get("p_value"), 3) if "p_value" in c else "n/a", note])
        lines.append(_table(["Pair", "Shared questions", f"Difference ({col})", "Interval", "McNemar p",
                             "Note"], crow))
        lines += ["", "Difference is the first model's pass rate minus the second's, on the same questions.", ""]

    lines += ["## Diagnostics", ""]
    if findings:
        for f in findings:
            ids = f" (ids {', '.join(f['ids'][:12])}{' ...' if len(f['ids']) > 12 else ''})" if f["ids"] else ""
            lines.append(f"- **{f['severity']}**, {f['check']}. {f['message']}{ids}")
    else:
        lines.append("- No problems found.")
    lines.append("")

    if cal and cal["disagreements"]:
        d = cal["disagreements"]
        lines += [f"## Where the grader and humans disagree ({len(d)})", ""]
        drow = []
        for x in d[:max_disagreements]:
            ans = str(x["answer"]).replace("\n", " ").replace("|", "/")
            drow.append([x["id"], x["model"], x["human"], x["grader"], str(x["reference"]).replace("|", "/"),
                         ans[:90] + ("..." if len(ans) > 90 else "")])
        lines.append(_table(["id", "Model", "Human", "Grader", "Key", "Answer"], drow))
        if len(d) > max_disagreements:
            lines.append(f"\n{len(d) - max_disagreements} more not shown. Run `gradecheck calibrate --json` for all.")
        lines.append("")

    tagged = [r["error_type"] for r in rows if r.get("error_type")]
    if tagged:
        lines += ["## Error types", ""]
        counts = {}
        for t in tagged:
            counts[t] = counts.get(t, 0) + 1
        lines.append(_table(["Error type", "Count", "Share"],
                            [[k, v, pct(v / len(tagged))] for k, v in sorted(counts.items(), key=lambda kv: -kv[1])]))
        lines.append("")
    return "\n".join(lines)
