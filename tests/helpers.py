import random


def simulate(true=0.6, sens=0.9, spec=0.8, n_items=1000, n_human=200, model="m", seed=0):
    """Rows where humans are right and the grader errs at known rates."""
    rng = random.Random(seed)
    rows = []
    for i in range(n_items):
        h = int(rng.random() < true)
        g = int(rng.random() < sens) if h else int(rng.random() > spec)
        r = {"id": str(i), "model": model, "task": "all", "grader": g, "answer": "x", "reference": "1",
             "humans": [], "grader_runs": [g]}
        if i < n_human:
            r["human"] = h
            r["humans"] = [h]
        rows.append(r)
    return rows
