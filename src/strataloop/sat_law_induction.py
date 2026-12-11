"""Finite empirical rule induction on SAT reuse, with frozen extrapolation.

The feature grammar is human supplied. The threshold and direction are fitted
only on training cohorts. A failed holdout is retained, not used for refitting.
"""
from random import Random
from .sat_probe import generate, digest
from .sat_discovery import measure


def workload(seed, period, n=6, regime="invert"):
    if type(period) is not int or period < 1:
        raise ValueError("invalid period")
    if regime not in ("invert", "one_bit"):
        raise ValueError("invalid regime")
    tasks = generate(seed=seed, families=4, turns=12, n=n)
    rng = Random(seed)
    bit = rng.randrange(1, n+1)
    for i, task in enumerate(tasks):
        if ((i % 12) // period) % 2:
            task["clauses"] = [
                [-lit if regime == "invert" or abs(lit) == bit else lit
                 for lit in clause] for clause in task["clauses"]]
    return tasks


def observe(seed, period, n=6, regime="invert"):
    evidence = measure(workload(seed, period, n, regime))
    return {"seed": seed, "period": period, "n": n, "regime": regime,
            "beneficial": evidence["outcome"], "evidence": evidence}


def predict(rule, period):
    if rule["kind"] == "constant":
        return rule["value"]
    return (period >= rule["threshold"]) == rule["increasing"]


def fit(rows):
    if not rows:
        raise ValueError("empty training data")
    if any(type(r["period"]) is not int or r["period"] < 1
           or type(r["beneficial"]) is not bool for r in rows):
        raise ValueError("invalid observation")
    candidates = [{"kind": "constant", "value": v} for v in (False, True)]
    for t in sorted({r["period"] for r in rows}):
        for direction in (False, True):
            candidates.append({"kind": "threshold", "threshold": t,
                               "increasing": direction})
    def errors(rule):
        return sum(predict(rule, r["period"]) != r["beneficial"] for r in rows)
    ranked = sorted(enumerate(candidates), key=lambda x: (errors(x[1]), x[0]))
    rule = ranked[0][1]
    return {"rule": rule, "training_errors": errors(rule),
            "candidate_count": len(candidates),
            "equally_good": sum(errors(c) == errors(rule) for c in candidates)}


def experiment():
    training = [observe(seed, p) for seed in (4101, 4103) for p in (1, 2, 3, 6)]
    fitted = fit(training)
    rule = fitted["rule"]
    # Different seed, size, and mutation mechanism; not used to choose rule.
    audit = [observe(seed, p, 7, "one_bit")
             for seed in (5101, 5103) for p in (1, 2, 4, 6)]
    counterexamples = [{"seed": r["seed"], "period": r["period"],
                        "predicted": predict(rule, r["period"]),
                        "observed": r["beneficial"],
                        "cohort_sha256": r["evidence"]["cohort_sha256"]}
                       for r in audit if predict(rule, r["period"]) != r["beneficial"]]
    return {"schema": "strataloop.sat-law-induction.v1",
            "scope": "synthetic unique-witness SAT; literal inspections only",
            "training": training, "fit": fitted, "rule_sha256": digest(rule),
            "audit": audit, "counterexamples": counterexamples,
            "status": "FALSIFIED_ON_HOLDOUT" if counterexamples else
                      "UNRESOLVED" if fitted["training_errors"] or fitted["equally_good"] != 1
                      else "SUPPORTED_IN_SCOPE",
            "rsi_verified": False}


if __name__ == "__main__":
    import json
    print(json.dumps(experiment(), sort_keys=True, allow_nan=False))
