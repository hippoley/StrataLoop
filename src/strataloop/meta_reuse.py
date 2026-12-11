"""Meta evaluation reuse: exact, episode-local sharing of solver observations.

Reuse is only for paired research comparisons, never deployment or final audit.
Logical costs charge both learners the full measured solver time even on a
cache hit; outer wall time charges actual work. Logical costs exclude Python
orchestration, and shared observations are not independent timing samples.
"""
import json
from dataclasses import asdict, replace
from statistics import median
from time import perf_counter_ns
from .meta_harness import Policy
from .meta_promotion import episode
from .meta_selection import cohort, evaluate
from .sat_probe import digest

MODES = ("direct", "task_only", "unshared", "shared")


def paired(incumbent, challenger, episodes, shared, evaluator=evaluate):
    pairs = []
    calls = hits = 0
    start = perf_counter_ns()
    for i, data in enumerate(episodes):
        cache = {}  # never cross an episode or a selection/validation split
        # Use distinct phase IDs even when task content happens to match.
        phases = {id(tasks): phase for phase, tasks in enumerate(data)}
        if len(phases) != 3:
            raise ValueError("episode phases must be distinct objects")
        results = {}
        for policy in ((incumbent, challenger) if i % 2 == 0 else (challenger, incumbent)):
            logical = 0
            def measured(solver, tasks):
                nonlocal logical, calls, hits
                key = (phases[id(tasks)], solver, digest(tasks))
                if shared and key in cache:
                    result = cache[key]
                    hits += 1
                else:
                    result = evaluator(solver, tasks)
                    calls += 1
                    if shared:
                        cache[key] = result
                elapsed = result["elapsed_ns"]
                if type(elapsed) is not int or elapsed < 0:
                    raise ValueError("invalid measured cost")
                logical += elapsed
                return result
            results[policy] = episode(policy, data, measured, lambda: logical)
        pairs.append({"incumbent": results[incumbent], "challenger": results[challenger]})
    passed = len(pairs) >= 2 and all(
        p["incumbent"]["complete"] and p["challenger"]["complete"]
        and p["incumbent"]["elapsed_ns"] > 0
        and 100*p["challenger"]["elapsed_ns"] <= 95*p["incumbent"]["elapsed_ns"]
        for p in pairs)
    return {"passed": passed, "pairs": pairs, "physical_calls": calls,
            "cache_hits": hits, "wall_ns": perf_counter_ns()-start,
            "cost_scope": "sum of measured solver evaluation times; no orchestration"}


def run_arm(mode, stages, audit, evaluator=evaluate):
    if mode not in MODES:
        raise ValueError("mode")
    start = perf_counter_ns()
    policy = Policy()
    ledger = []
    for g, (screen, validation, task) in enumerate(stages):
        prior = policy
        selection = check = None
        if mode in ("shared", "unshared"):
            candidate = (replace(policy,breadth=3-policy.breadth) if g%2==0
                         else replace(policy,direction=-policy.direction))
            selection = paired(policy,candidate,screen,mode=="shared",evaluator)
            if selection["passed"]:
                check = paired(policy,candidate,validation,mode=="shared",evaluator)
                if check["passed"]:
                    policy = candidate
        if mode == "direct":
            outcome = {"outcome": evaluator(policy.solver,task[2]), "policy":asdict(policy)}
        else:
            outcome = episode(policy,task,evaluator)
            policy = Policy(**outcome["policy"])
        ledger.append({"prior":asdict(prior),"next":asdict(policy),
                       "selection":selection,"validation":check,"task":outcome})
    final = evaluator(policy.solver,audit)
    comparisons = [r[k] for r in ledger for k in ("selection","validation") if r[k] is not None]
    return {"ledger":ledger,"audit":final,"total_ns":perf_counter_ns()-start,
            "completed":sum(r["task"]["outcome"]["completed"] for r in ledger),
            "meta_physical_calls":sum(r["physical_calls"] for r in comparisons),
            "meta_cache_hits":sum(r["cache_hits"] for r in comparisons)}


def experiment():
    groups = {}
    for seed in (8713,8729,8741):
        def data(offset):
            return (cohort(seed*1000+offset,100,2),
                    cohort(seed*1000+offset+1,100,4),
                    cohort(seed*1000+offset+2,100,16))
        stages = [([data(g*50),data(g*50+3)],
                   [data(g*50+6),data(g*50+9)],data(g*50+12))
                  for g in range(6)]
        audit = cohort(seed*1000+999,120,16)
        trials = [{m:run_arm(m,stages,audit) for m in MODES[i:]+MODES[:i]}
                  for i in range(4)]
        summary = {m:{"median_total_ns":median(t[m]["total_ns"] for t in trials),
                      "completed":[t[m]["completed"] for t in trials],
                      "audit_completed":[t[m]["audit"]["completed"] for t in trials],
                      "physical_calls":[t[m]["meta_physical_calls"] for t in trials],
                      "cache_hits":[t[m]["meta_cache_hits"] for t in trials]}
                   for m in MODES}
        groups[str(seed)] = {"stages":stages,"audit":audit,"trials":trials,
                             "cohort_sha256":digest([stages,audit]),"summary":summary}
    return {"schema":"strataloop.meta-reuse.v0.1","groups":groups,
            "rsi_verified":False,
            "scope":"same-episode exact evaluation reuse; no cross-generation transfer claim"}


if __name__ == "__main__":
    print(json.dumps(experiment(),sort_keys=True,allow_nan=False))
