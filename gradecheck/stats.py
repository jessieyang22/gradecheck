"""Small statistics helpers. Standard library only."""

import math
import random
from statistics import NormalDist

_Z = NormalDist()


def z_for(confidence):
    return _Z.inv_cdf(0.5 + confidence / 2)


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else float("nan")


def variance(xs):
    xs = list(xs)
    if len(xs) < 2:
        return 0.0
    m = mean(xs)
    return sum((x - m) ** 2 for x in xs) / (len(xs) - 1)


def wilson_interval(successes, n, confidence=0.95):
    """Wilson score interval for a proportion. Works well for small n and rates near 0 or 1."""
    if n == 0:
        return (float("nan"), float("nan"))
    z = z_for(confidence)
    p = successes / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def confusion(truth, pred, labels=None):
    """Counts as {(truth, pred): n}."""
    if labels is None:
        labels = sorted(set(truth) | set(pred))
    m = {(a, b): 0 for a in labels for b in labels}
    for t, p in zip(truth, pred):
        m[(t, p)] = m.get((t, p), 0) + 1
    return labels, m


def cohen_kappa(a, b, weights=None):
    """Cohen's kappa between two raters.

    weights: None for nominal labels, "linear" or "quadratic" for ordinal numeric labels.
    """
    a, b = list(a), list(b)
    if len(a) != len(b):
        raise ValueError("raters must label the same items")
    n = len(a)
    if n == 0:
        return float("nan")
    labels = sorted(set(a) | set(b))
    k = len(labels)
    idx = {lab: i for i, lab in enumerate(labels)}
    obs = [[0.0] * k for _ in range(k)]
    for x, y in zip(a, b):
        obs[idx[x]][idx[y]] += 1
    row = [sum(obs[i]) for i in range(k)]
    col = [sum(obs[i][j] for i in range(k)) for j in range(k)]

    def w(i, j):
        if weights is None:
            return 0.0 if i == j else 1.0
        span = (k - 1) or 1
        d = abs(i - j) / span
        return d if weights == "linear" else d * d

    o = sum(w(i, j) * obs[i][j] for i in range(k) for j in range(k)) / n
    e = sum(w(i, j) * row[i] * col[j] for i in range(k) for j in range(k)) / (n * n)
    if e == 0:
        return 1.0 if o == 0 else float("nan")
    return 1 - o / e


def fleiss_kappa(ratings):
    """Fleiss' kappa. ratings is a list of items, each a list of labels from its raters.

    Every item needs the same number of raters.
    """
    ratings = [list(r) for r in ratings if r]
    if not ratings:
        return float("nan")
    m = len(ratings[0])
    if m < 2 or any(len(r) != m for r in ratings):
        raise ValueError("Fleiss' kappa needs the same number (2+) of ratings per item")
    labels = sorted({x for r in ratings for x in r})
    n = len(ratings)
    p_j = {lab: 0.0 for lab in labels}
    p_bar = 0.0
    for r in ratings:
        counts = {lab: r.count(lab) for lab in labels}
        for lab in labels:
            p_j[lab] += counts[lab]
        p_bar += (sum(c * c for c in counts.values()) - m) / (m * (m - 1))
    p_bar /= n
    p_e = sum((v / (n * m)) ** 2 for v in p_j.values())
    if p_e == 1:
        return 1.0
    return (p_bar - p_e) / (1 - p_e)


def kappa_label(k):
    """Landis and Koch (1977) wording. A rough guide only."""
    if k != k:
        return "undefined"
    if k < 0:
        return "worse than chance"
    for cut, name in ((0.2, "slight"), (0.4, "fair"), (0.6, "moderate"), (0.8, "substantial")):
        if k <= cut:
            return name
    return "almost perfect"


def binom_cdf(k, n, p=0.5):
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(0, k + 1))


def mcnemar_exact(b, c):
    """Two-sided exact McNemar p-value from the discordant counts b and c."""
    n = b + c
    if n == 0:
        return 1.0
    return min(1.0, 2 * binom_cdf(min(b, c), n))


def pearson(xs, ys):
    xs, ys = list(xs), list(ys)
    if len(xs) < 3:
        return float("nan")
    mx, my = mean(xs), mean(ys)
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    if sx == 0 or sy == 0:
        return float("nan")
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy)


def ranks(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        avg = (i + j) / 2 + 1
        for t in range(i, j + 1):
            r[order[t]] = avg
        i = j + 1
    return r


def spearman(xs, ys):
    return pearson(ranks(list(xs)), ranks(list(ys)))


def bootstrap(stat, groups, n_boot=2000, confidence=0.95, seed=0):
    """Percentile bootstrap CI.

    groups is a list of lists. Each list is resampled on its own, and stat(*resampled) is called.
    Returns (low, high). Non-finite draws are dropped.
    """
    rng = random.Random(seed)
    draws = []
    for _ in range(n_boot):
        sample = [[g[rng.randrange(len(g))] for _ in range(len(g))] if g else [] for g in groups]
        v = stat(*sample)
        if v == v and not math.isinf(v):
            draws.append(v)
    if not draws:
        return (float("nan"), float("nan"))
    draws.sort()
    lo_i = int((1 - confidence) / 2 * len(draws))
    hi_i = min(len(draws) - 1, int((1 + confidence) / 2 * len(draws)))
    return (draws[lo_i], draws[hi_i])
