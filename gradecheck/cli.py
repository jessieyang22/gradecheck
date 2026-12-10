"""Command line: python -m gradecheck <command> ..."""

import argparse
import json
import math
import sys

from . import __version__
from .calibrate import calibrate
from .compare import compare_models
from .data import load, save_jsonl
from .diagnose import diagnose
from .estimate import corrected_pass_rate, plan_kappa_sample_size, plan_sample_size, ppi_pass_rate
from .graders import GRADERS, grade_rows
from .report import build_report, ci_pct, num, pct


def _clean(o):
    if isinstance(o, float) and (math.isnan(o) or math.isinf(o)):
        return None
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    return o


def _dump(obj):
    print(json.dumps(_clean(obj), indent=2))


def cmd_report(a):
    rows = load(a.file)
    text = build_report(rows, title=a.title, confidence=a.confidence, n_boot=a.boot, seed=a.seed)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
        print(f"Wrote {a.out}")
    else:
        print(text)


def cmd_calibrate(a):
    res = calibrate(load(a.file), grader_col=a.grader, human_col=a.human, by=a.by,
                    confidence=a.confidence, n_boot=a.boot, seed=a.seed)
    if a.json:
        return _dump(res)
    o = res["overall"]
    if res["binary"]:
        print(f"Answers with both labels: {o['n']}")
        print(f"Agreement:   {pct(o['agreement'])} ({ci_pct(o['agreement_ci'])})")
        print(f"Kappa:       {num(o['kappa'])} ({num(o['kappa_ci'][0])} to {num(o['kappa_ci'][1])}), {o['kappa_label']}")
        print(f"Sensitivity: {pct(o['sensitivity'])} of human passes, grader also passed")
        print(f"Specificity: {pct(o['specificity'])} of human fails, grader also failed")
        print(f"False passes {o['false_pass']}, false fails {o['false_fail']}")
        print(f"Leniency:    grader pass rate minus human is {pct(o['leniency'])}")
    else:
        print(json.dumps(_clean(o), indent=2))
    if "human_agreement" in res:
        ha = res["human_agreement"]
        print(f"Human vs human: Fleiss kappa {num(ha['fleiss_kappa'])} ({ha['kappa_label']})")


def cmd_estimate(a):
    rows = load(a.file)
    models = [a.model] if a.model else sorted({r["model"] for r in rows})
    out = []
    for m in models:
        rg = corrected_pass_rate(rows, a.grader, a.human, m, a.confidence, a.boot, a.seed)
        pp = ppi_pass_rate(rows, a.grader, a.human, m, a.confidence)
        out.append({"model": m, "rogan_gladen": rg, "ppi": pp})
    if a.json:
        return _dump(out)
    for o in out:
        rg, pp = o["rogan_gladen"], o["ppi"]
        print(f"{o['model']}: grader says {pct(rg['grader_pass_rate'])} on {rg['n_graded']} answers, "
              f"{rg['n_human_this_model']} checked by humans")
        print(f"  Rogan-Gladen corrected: {pct(rg['corrected_pass_rate'])} ({ci_pct(rg['ci'])})")
        print(f"  PPI corrected:          {pct(pp['estimate'])} ({ci_pct(pp['ci'])})")
        print(f"  Humans only:            {pct(pp['human_only_estimate'])} ({ci_pct(pp['human_only_ci'])})")
        if not pp["grader_helps"]:
            print("  The grader doesn't narrow the interval here. Trust the human sample over it.")


def cmd_diagnose(a):
    f = diagnose(load(a.file))
    if a.json:
        return _dump(f)
    if not f:
        print("No problems found.")
    for x in f:
        ids = f" [{', '.join(x['ids'][:10])}{' ...' if len(x['ids']) > 10 else ''}]" if x["ids"] else ""
        print(f"{x['severity'].upper():6} {x['check']}: {x['message']}{ids}")
    if any(x["severity"] == "high" for x in f) and a.strict:
        sys.exit(1)


def cmd_compare(a):
    res = compare_models(load(a.file), a.a, a.b, col=a.column, confidence=a.confidence, n_boot=a.boot, seed=a.seed)
    if a.json:
        return _dump(res)
    print(f"{a.a} {pct(res['rate_a'])} vs {a.b} {pct(res['rate_b'])} on {res['n_shared']} shared questions")
    print(f"Difference {pct(res['difference'])} ({ci_pct(res['ci'])})")
    if "p_value" in res:
        print(f"{a.a} alone right {res['a_wins']}, {a.b} alone right {res['b_wins']}, McNemar p = {num(res['p_value'], 4)}")


def cmd_grade(a):
    rows = load(a.file)
    errs = grade_rows(rows, a.method, column=a.column, rel_tol=a.rel_tol, abs_tol=a.abs_tol)
    save_jsonl(rows, a.out)
    print(f"Graded {len(rows) - len(errs)} rows with '{a.method}' into column '{a.column}'. Wrote {a.out}")
    for i, e in errs[:10]:
        print(f"  skipped {i}: {e}")


def cmd_judge(a):
    from .judge import JudgeError, judge_rows
    rows = load(a.file)
    if a.limit:
        rows = rows[: a.limit]
    rubric = open(a.rubric, encoding="utf-8").read() if a.rubric else None
    try:
        info = judge_rows(rows, runs=a.runs, model=a.model, rubric=rubric,
                          progress=lambda i, n: print(f"\r{i}/{n}", end="", file=sys.stderr))
    except JudgeError as e:
        print(f"\n{e}", file=sys.stderr)
        sys.exit(2)
    print(file=sys.stderr)
    save_jsonl(rows, a.out)
    print(f"Judged {info['rows']} rows x {info['runs']} run(s) with {info['model']}. Wrote {a.out}")
    if info["unparsed_rows"]:
        print(f"{info['unparsed_rows']} rows had a reply the judge parser couldn't read")


def cmd_plan(a):
    n = plan_sample_size(a.margin, a.expected, a.confidence, a.population)
    print(f"To estimate a pass rate or agreement rate within +/- {a.margin * 100:g} points: {n} human labels")
    k = plan_kappa_sample_size(a.kappa, a.kappa_margin, a.expected, a.confidence)
    print(f"To pin kappa near {a.kappa} within +/- {a.kappa_margin}: about {k} human labels")


def main(argv=None):
    p = argparse.ArgumentParser(prog="gradecheck", description="Check whether your AI grader can be trusted.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp, needs_file=True):
        if needs_file:
            sp.add_argument("file", help="results file (.jsonl, .json or .csv)")
        sp.add_argument("--confidence", type=float, default=0.95)
        sp.add_argument("--boot", type=int, default=2000, help="bootstrap draws")
        sp.add_argument("--seed", type=int, default=0)
        sp.add_argument("--json", action="store_true", help="print JSON")

    s = sub.add_parser("report", help="full Markdown report")
    common(s)
    s.add_argument("--out", "-o")
    s.add_argument("--title", default="Eval check")
    s.set_defaults(fn=cmd_report)

    s = sub.add_parser("calibrate", help="grader vs human agreement")
    common(s)
    s.add_argument("--grader", default="grader")
    s.add_argument("--human", default="human")
    s.add_argument("--by", default="task")
    s.set_defaults(fn=cmd_calibrate)

    s = sub.add_parser("estimate", help="pass rate corrected for grader error")
    common(s)
    s.add_argument("--grader", default="grader")
    s.add_argument("--human", default="human")
    s.add_argument("--model")
    s.set_defaults(fn=cmd_estimate)

    s = sub.add_parser("diagnose", help="find problems in the eval itself")
    common(s)
    s.add_argument("--strict", action="store_true", help="exit 1 on any high-severity finding (for CI)")
    s.set_defaults(fn=cmd_diagnose)

    s = sub.add_parser("compare", help="paired test between two models")
    common(s)
    s.add_argument("a")
    s.add_argument("b")
    s.add_argument("--column", default="grader")
    s.set_defaults(fn=cmd_compare)

    s = sub.add_parser("grade", help="grade with a rule (exact, numeric, ...)")
    s.add_argument("file")
    s.add_argument("--method", choices=sorted(GRADERS), default="numeric")
    s.add_argument("--column", default="grader")
    s.add_argument("--rel-tol", type=float, default=0.01)
    s.add_argument("--abs-tol", type=float, default=0.0)
    s.add_argument("--out", "-o", required=True)
    s.set_defaults(fn=cmd_grade)

    s = sub.add_parser("judge", help="grade with Claude (needs ANTHROPIC_API_KEY)")
    s.add_argument("file")
    s.add_argument("--runs", type=int, default=3)
    s.add_argument("--model")
    s.add_argument("--rubric", help="text file with grading instructions")
    s.add_argument("--limit", type=int)
    s.add_argument("--out", "-o", required=True)
    s.set_defaults(fn=cmd_judge)

    s = sub.add_parser("plan", help="how many human labels you need")
    common(s, needs_file=False)
    s.add_argument("--margin", type=float, default=0.05)
    s.add_argument("--expected", type=float, default=0.5)
    s.add_argument("--population", type=int)
    s.add_argument("--kappa", type=float, default=0.7)
    s.add_argument("--kappa-margin", type=float, default=0.1)
    s.set_defaults(fn=cmd_plan)

    a = p.parse_args(argv)
    try:
        a.fn(a)
    except (ValueError, FileNotFoundError) as e:
        print(f"error: {e}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
