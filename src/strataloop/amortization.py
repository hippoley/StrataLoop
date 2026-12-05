"""Amortization control: discover once, then freeze a solver for future tasks.

No audit-driven promotion. Every arm solves exactly the same deployment
tasks; search is additional and charged. Synthetic SAT calibration only.
"""
import json
from statistics import median
from time import perf_counter_ns
from .meta_selection import SOLVERS, cohort, evaluate
from .sat_probe import digest

MODES = ("direct", "fixed_policy", "one_shot")


def run(mode, calibration, batches, evaluator=evaluate):
    if mode not in MODES:
        raise ValueError("invalid mode")
    start = perf_counter_ns()
    discovery = []
    rows = []
    winner = "g3"
    if mode == "one_shot":
        discovery = [evaluator(s, calibration) for s in SOLVERS]
        winner = min(discovery, key=lambda x: (-x["completed"], x["elapsed_ns"]))["solver"]
    initial_ns = perf_counter_ns() - start
    for i, tasks in enumerate(batches):
        search = []
        before = perf_counter_ns()
        if mode == "fixed_policy":
            # Cheap fixed two-candidate learner, on calibration only.
            # Do not use deployment outcomes to choose the current action.
            search = [evaluator(s, calibration) for s in (SOLVERS[i%4], SOLVERS[(i+1)%4])]
            winner = min(search, key=lambda x: (-x["completed"], x["elapsed_ns"]))["solver"]
        result = evaluator(winner, tasks)
        rows.append({"search":search, "deployment":result,
                     "elapsed_ns":perf_counter_ns()-before})
    return {"discovery":discovery, "initial_ns":initial_ns, "batches":rows,
            "total_ns":perf_counter_ns()-start,
            "completed":sum(r["deployment"]["completed"] for r in rows)}


def experiment():
    groups = {}
    for seed in (1409, 1511, 1601):
        calibration = cohort(seed*1000, 120, 6)
        batches = [cohort(seed*1000+i+1, 120, 8) for i in range(16)]
        trials = []
        for i in range(6):
            offset=i%len(MODES)
            trials.append({m:run(m,calibration,batches) for m in MODES[offset:]+MODES[:offset]})
        summary = {}
        for mode in MODES:
            arms=[t[mode] for t in trials]
            summary[mode]={"median_total_ns":median(a["total_ns"] for a in arms),
                           "raw_total_ns":[a["total_ns"] for a in arms],
                           "completed":[a["completed"] for a in arms],
                           "median_initial_ns":median(a["initial_ns"] for a in arms),
                           "median_prefix_ns":[median(a["initial_ns"]+sum(r["elapsed_ns"] for r in a["batches"][:k]) for a in arms)
                                               for k in (1,2,4,8,16)]}
        groups[str(seed)]={"calibration":calibration,"batches":batches,
                           "cohort_sha256":digest([calibration,batches]),"trials":trials,"summary":summary}
    return {"schema":"strataloop.amortization.v0.1","groups":groups,
            "prefix_batches":[1,2,4,8,16],"rsi_verified":False}


if __name__=="__main__":
    import sys
    r=experiment()
    print(json.dumps({k:v["summary"] for k,v in r["groups"].items()},sort_keys=True),file=sys.stderr)
    print(json.dumps(r,sort_keys=True,allow_nan=False))
