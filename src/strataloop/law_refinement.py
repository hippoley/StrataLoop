"""Counterexample-guided refinement with a fresh, frozen final audit.

Only declared pre-execution features are eligible. A correction is not a
scientific law: final audit, ambiguity and total research cost remain visible.
"""
from time import perf_counter_ns
from .sat_law_induction import observe, fit, predict
from .sat_probe import digest


def errors(rule, rows):
    return [r for r in rows if classify(rule, r) != r["beneficial"]]


def classify(rule, row):
    if rule["kind"] == "split":
        return predict(rule["branches"][str(row[rule["feature"]])], row["period"]) if str(row[rule["feature"]]) in rule["branches"] else None
    return predict(rule, row["period"])


def refine(original, training, revision):
    pool = training + revision
    old_errors = errors(original, pool)
    if not old_errors:
        return {"rule": original, "status": "NO_COUNTEREXAMPLE", "trials": []}
    trials = []
    # Predeclared feature grammar, no access to evidence outcomes at dispatch.
    for feature in ("regime", "n"):
        values = sorted({r[feature] for r in pool})
        if len(values) < 2:
            continue
        groups = {str(v): [r for r in pool if r[feature] == v] for v in values}
        if any(len(g) < 2 for g in groups.values()):
            continue
        fits = {v: fit(g) for v, g in groups.items()}
        rule = {"kind": "split", "feature": feature,
                "branches": {v: f["rule"] for v, f in fits.items()}}
        trials.append({"rule": rule, "errors": len(errors(rule, pool)),
                       "fits": fits})
    trials.sort(key=lambda t: (t["errors"], len(t["rule"]["branches"]), t["rule"]["feature"]))
    if not trials or trials[0]["errors"] >= len(old_errors):
        return {"rule": original, "status": "NO_IMPROVEMENT", "trials": trials}
    if len(trials) > 1 and trials[0]["errors"] == trials[1]["errors"] and len(trials[0]["rule"]["branches"]) == len(trials[1]["rule"]["branches"]):
        return {"rule": original, "status": "AMBIGUOUS_FEATURE", "trials": trials}
    return {"rule": trials[0]["rule"], "status": "CANDIDATE", "trials": trials}


def experiment():
    start = perf_counter_ns()
    # Factorial crossing removes the previous regime/size confounding.
    training = [observe(s,p,n,"invert") for s in (4101,4103)
                for n in (6,7) for p in (1,2,3,6)]
    original = fit(training)["rule"]
    revision = [observe(s,p,n,"one_bit") for s in (5101,5103)
                for n in (6,7) for p in (1,2,3,6)]
    refined = refine(original, training, revision)
    frozen = digest(refined["rule"])
    research_ns = perf_counter_ns()-start
    audit = [observe(s,p,n,regime) for s in (6101,6103)
             for n in (6,7) for regime in ("invert","one_bit") for p in (1,2,4,6)]
    old = errors(original,audit)
    new = errors(refined["rule"],audit)
    return {"schema":"strataloop.law-refinement.v1",
            "training":training,"revision":revision,"audit":audit,
            "original":original,"refinement":refined,"frozen_sha256":frozen,
            "research_ns":research_ns,"total_ns":perf_counter_ns()-start,
            "baseline_errors":len(old),"refined_errors":len(new),
            "counterexamples":[{"seed":r["seed"],"period":r["period"],"n":r["n"],
                                "regime":r["regime"],"cohort_sha256":r["evidence"]["cohort_sha256"]} for r in new],
            "status":"IMPROVED_IN_SCOPE" if refined["status"]=="CANDIDATE" and len(new)<len(old) else "NO_VERIFIED_IMPROVEMENT",
            "rsi_verified":False}


if __name__ == "__main__":
    import json
    print(json.dumps(experiment(),sort_keys=True,allow_nan=False))
