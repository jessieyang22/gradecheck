"""Rule-based graders for when an exact answer exists.

The numeric grader reads finance-style numbers: $1.2B, (3.4), 12.5%, 1,234, 250 bps, 3.1 million.
"""

import re
import string

_SCALE = {
    "k": 1e3, "thousand": 1e3, "m": 1e6, "mm": 1e6, "mn": 1e6, "million": 1e6,
    "b": 1e9, "bn": 1e9, "billion": 1e9, "t": 1e12, "tn": 1e12, "trillion": 1e12,
}

_NUM = re.compile(
    r"(?<![\w.])(?P<neg>\()?\s*(?P<sign>[-−+])?\s*[$€£]?\s*"
    r"(?P<num>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d*\.\d+|\d+)\s*"
    r"(?:(?P<unit>%|percent|bps|bp|basis points|thousand|million|billion|trillion|mm|mn|bn|tn|k|m|b|t)(?![A-Za-z]))?\)?",
    re.IGNORECASE,
)


def parse_numbers(text):
    """All numbers in text as (value, kind). kind is "percent", "bps" or "plain"."""
    out = []
    for m in _NUM.finditer(str(text)):
        v = float(m.group("num").replace(",", ""))
        if m.group("neg") and m.group(0).rstrip().endswith(")"):
            v = -v
        if m.group("sign") in ("-", "−"):
            v = -v
        unit = (m.group("unit") or "").lower()
        kind = "plain"
        if unit in ("%", "percent"):
            kind = "percent"
        elif unit in ("bps", "bp", "basis points"):
            kind = "bps"
        elif unit in _SCALE:
            v *= _SCALE[unit]
        out.append((v, kind))
    return out


def parse_number(text):
    """The last number in text, the usual spot for a final answer. Percent is returned as 12.5, not 0.125."""
    nums = parse_numbers(text)
    return nums[-1] if nums else None


def _close(a, b, rel_tol, abs_tol):
    return abs(a - b) <= max(abs_tol, rel_tol * max(abs(a), abs(b)))


def numeric_match(reference, answer, rel_tol=0.01, abs_tol=0.0, any_number=True):
    """1 if the answer states the reference number within tolerance.

    Percent and bps are compared on the same scale (1% = 100 bps). With any_number,
    any number in the answer can match. Otherwise only the last one counts.
    """
    ref = parse_number(reference)
    if ref is None:
        raise ValueError(f"reference has no number: {reference!r}")
    cands = parse_numbers(answer)
    if not any_number:
        cands = cands[-1:]

    def to_pct(v, kind):
        return v / 100 if kind == "bps" else v

    rv, rk = ref
    for v, k in cands:
        if rk in ("percent", "bps") or k in ("percent", "bps"):
            if _close(to_pct(rv, rk), to_pct(v, k), rel_tol, abs_tol):
                return 1
            # a model may write 0.125 for 12.5%
            if rk == "percent" and k == "plain" and _close(rv, v * 100, rel_tol, abs_tol):
                return 1
        elif _close(rv, v, rel_tol, abs_tol):
            return 1
    return 0


def normalize_text(s):
    s = str(s).lower().strip()
    s = s.translate(str.maketrans("", "", string.punctuation))
    s = re.sub(r"\b(a|an|the)\b", " ", s)
    return " ".join(s.split())


def exact(reference, answer, **_):
    return int(str(reference).strip() == str(answer).strip())


def normalized(reference, answer, **_):
    return int(normalize_text(reference) == normalize_text(answer))


def contains(reference, answer, **_):
    return int(normalize_text(reference) in normalize_text(answer))


def regex(reference, answer, **_):
    return int(re.search(str(reference), str(answer), re.IGNORECASE | re.DOTALL) is not None)


def numeric(reference, answer, rel_tol=0.01, abs_tol=0.0, **_):
    return numeric_match(reference, answer, rel_tol=rel_tol, abs_tol=abs_tol)


GRADERS = {
    "exact": exact,
    "normalized": normalized,
    "contains": contains,
    "regex": regex,
    "numeric": numeric,
}


def grade_rows(rows, method, column="grader", **kw):
    """Grade every row with a rule and write the verdict into row[column]."""
    fn = GRADERS[method]
    errors = []
    for r in rows:
        try:
            r[column] = fn(r.get("reference", ""), r.get("answer", ""), **kw)
        except ValueError as e:
            r[column] = None
            errors.append((r["id"], str(e)))
    return errors
