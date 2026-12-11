"""Pre-solve structural features and frozen empirical reuse rules.

Features consume only the CNF cohort, never witnesses, timing or outcomes.
The candidate grammar is finite; this is not autonomous concept invention.
"""
from fractions import Fraction
from time import perf_counter_ns
from .sat_law_induction import workload, fit, predict
from .sat_discovery import measure
from .sat_probe import digest


def features(tasks):
    previous = {}
    transitions = changed = distance = union = 0
    for task in tasks:
        clauses = {tuple(sorted(c)) for c in task["clauses"]}
        family = task["family"]
        if family in previous:
            old = previous[family]
            transitions += 1
            changed += int(old != clauses)
            distance += len(old ^ clauses)
            union += len(old | clauses)
        previous[family] = clauses
    return {"change_rate": Fraction(changed, max(1, transitions)),
            "clause_distance": Fraction(distance, max(1, union))}


def expressions(raw):
    # Finite compositional grammar; exact rational arithmetic.
    a, b = raw["change_rate"], raw["clause_distance"]
    return {"change_rate": a, "clause_distance": b,
            "joint_drift": a*b, "combined_drift": a+b}


def induce(rows):
    if not rows:
        raise ValueError("empty training cohort")
    candidates = []
    vectors = [expressions(features(r["tasks"])) for r in rows]
    for name in vectors[0]:
        values = [v[name] for v in vectors]
        for threshold in sorted(set(values))[1:]:
            for increasing in (False, True):
                rule = {"feature": name, "threshold": [threshold.numerator, threshold.denominator],
                        "increasing": increasing}
                # Explicit comparison avoids Python chained-comparison semantics.
                mistakes = sum(((v >= threshold) == increasing) != r["beneficial"]
                               for v, r in zip(values, rows))
                candidates.append((mistakes, rule))
    constants = [(sum(r["beneficial"] != v for r in rows), {"constant": v})
                 for v in (False, True)]
    candidates = constants + candidates
    candidates.sort(key=lambda x: (x[0], len(x[1]), str(x[1])))
    return {"rule": candidates[0][1], "errors": candidates[0][0],
            "candidate_count": len(candidates),
            "ties": sum(e == candidates[0][0] for e, _ in candidates)}


def classify(rule, tasks):
    if "constant" in rule:
        return rule["constant"]
    value = expressions(features(tasks))[rule["feature"]]
    return (value >= Fraction(*rule["threshold"])) == rule["increasing"]


def sample(seed, period, n, regime):
    tasks = workload(seed, period, n, regime)
    evidence = measure(tasks)
    return {"tasks": tasks, "period": period, "beneficial": evidence["outcome"],
            "cohort_sha256": evidence["cohort_sha256"], "evidence": evidence}


def experiment():
    start = perf_counter_ns()
    training = [sample(s,p,n,r) for s in (7101,7103) for p in (1,2,3,6)
                for n in (6,7) for r in ("invert","one_bit")]
    baseline = fit(training)["rule"]
    fitted = induce(training)
    frozen = digest(fitted["rule"])
    training_ns = perf_counter_ns()-start
    audit = [sample(s,p,8,r) for s in (8101,8103) for p in (1,2,4,6)
             for r in ("invert","one_bit")]
    base_errors = sum(predict(baseline,r["period"]) != r["beneficial"] for r in audit)
    misses = [r["cohort_sha256"] for r in audit if classify(fitted["rule"],r["tasks"]) != r["beneficial"]]
    return {"schema":"strataloop.feature-discovery.v1",
            "training":training,"audit":audit,"baseline":baseline,"fit":fitted,
            "frozen_sha256":frozen,"baseline_errors":base_errors,
            "feature_errors":len(misses),"counterexamples":misses,
            "training_ns":training_ns,"total_ns":perf_counter_ns()-start,
            "status":"IMPROVED_IN_SCOPE" if len(misses)<base_errors else "NO_VERIFIED_IMPROVEMENT",
            "rsi_verified":False}


if __name__ == "__main__":
    import json
    print(json.dumps(experiment(),sort_keys=True,allow_nan=False))
