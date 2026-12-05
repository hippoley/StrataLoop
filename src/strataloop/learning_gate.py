"""Cost-aware learning gate: learn whether to buy one-shot solver discovery.

Context = declared future workload length and size, never future results.
Train on prior episodes with both actions measured and charged. Freeze gate
before evaluation on distinct seeds. Compare inexpensive fixed policies.
"""
import json
from statistics import median
from time import perf_counter_ns
from .amortization import run
from .meta_selection import cohort
from .sat_probe import digest

HORIZONS = (8, 32, 128)
MODES = ("direct", "one_shot", "threshold", "learned")


def episode(seed, n, horizon):
    return {"n": n, "horizon": horizon, "calibration": cohort(seed*100, n, 6),
            "batches": [cohort(seed*100+i+1, n, 8) for i in range(horizon//8)]}


def train_gate(episodes, runner=run):
    start = perf_counter_ns()
    samples = []
    for e in episodes:
        direct = runner("direct", e["calibration"], e["batches"])
        learn = runner("one_shot", e["calibration"], e["batches"])
        samples.append({"n":e["n"],"horizon":e["horizon"],
                        "direct_ns":direct["total_ns"],"learn_ns":learn["total_ns"],
                        "direct_completed":direct["completed"],"learn_completed":learn["completed"]})
    # Conservative: only enable a bucket if all observed pairs completed and
    # each showed at least 5 percent net saving. Unknown buckets default direct.
    decisions = {}
    for n,h in sorted({(s["n"],s["horizon"]) for s in samples}):
        rows=[s for s in samples if (s["n"],s["horizon"])==(n,h)]
        decisions[f"{n}:{h}"]=len(rows)>=2 and all(
            s["direct_completed"]==s["learn_completed"]==h and
            s["learn_ns"]<=.95*s["direct_ns"] for s in rows)
    return {"decisions":decisions,"samples":samples,"training_ns":perf_counter_ns()-start}


def choose(mode,e,policy):
    if mode in ("direct","one_shot"):
        return mode
    if mode=="threshold":
        return "one_shot" if e["horizon"]>=64 else "direct"
    if mode=="learned":
        return "one_shot" if policy.get(f'{e["n"]}:{e["horizon"]}',False) else "direct"
    raise ValueError("invalid gate mode")


def assess(mode,episodes,policy,runner=run):
    rows=[]
    start=perf_counter_ns()
    for e in episodes:
        action=choose(mode,e,policy)
        r=runner(action,e["calibration"],e["batches"])
        rows.append({"action":action,"n":e["n"],"horizon":e["horizon"],"result":r})
    return {"rows":rows,"elapsed_ns":perf_counter_ns()-start,
            "completed":sum(r["result"]["completed"] for r in rows)}


def experiment():
    training=[episode(2000+i*10+j,n,h)
              for i,(n,h) in enumerate((n,h) for n in (60,120) for h in HORIZONS)
              for j in range(2)]
    frozen=train_gate(training)
    evaluation=[episode(3000+i*10+j,n,h)
                for i,(n,h) in enumerate((n,h) for n in (60,120) for h in HORIZONS)
                for j in range(2)]
    trials=[]
    for i in range(4):
        order=MODES[i:]+MODES[:i]
        trials.append({m:assess(m,evaluation,frozen["decisions"]) for m in order})
    summary={}
    for m in MODES:
        cost=frozen["training_ns"] if m=="learned" else 0
        summary[m]={"training_ns":cost,
                    "median_deployment_ns":median(t[m]["elapsed_ns"] for t in trials),
                    "median_total_ns":cost+median(t[m]["elapsed_ns"] for t in trials),
                    "completed":[t[m]["completed"] for t in trials],
                    "learn_actions":[sum(r["action"]=="one_shot" for r in t[m]["rows"]) for t in trials]}
    return {"schema":"strataloop.learning-gate.v0.1","training":training,
            "evaluation":evaluation,"training_sha256":digest(training),
            "evaluation_sha256":digest(evaluation),"gate":frozen,"trials":trials,
            "summary":summary,"rsi_verified":False}


if __name__=="__main__":
    import sys
    r=experiment()
    print(json.dumps({"summary":r["summary"],"decisions":r["gate"]["decisions"]},sort_keys=True),file=sys.stderr)
    print(json.dumps(r,sort_keys=True,allow_nan=False))
