"""Meta-harness v0.2: paired promotion of a bounded candidate generator.

A generator is evaluated by running the task learner on a separate episode,
not by observing the speed of one solver. Meta trials never see deployment
or final audit tasks. All rejected trials remain in the outer wall cost.
"""
from dataclasses import asdict, replace
from statistics import median
from time import perf_counter_ns
import json
from .meta_harness import Policy, complete
from .meta_selection import cohort, evaluate
from .sat_probe import digest

MODES = ("direct", "task_only", "meta_frozen", "meta_promoted")


def episode(policy, data, evaluator=evaluate, clock=perf_counter_ns):
    screen, validation, apply = data
    start = clock()
    base = evaluator(policy.solver, screen)
    candidates = [evaluator(p.solver, screen) for p in policy.proposals()
                  if p.solver != policy.solver]
    eligible = [r for r in candidates if complete(r, screen)]
    checked = []
    if complete(base, screen) and eligible:
        best = min(eligible, key=lambda r: r["elapsed_ns"])
        if best["elapsed_ns"] < base["elapsed_ns"]:
            old = evaluator(policy.solver, validation)
            new = evaluator(best["solver"], validation)
            checked = [old, new]
            if (complete(old, validation) and complete(new, validation)
                    and new["elapsed_ns"] < old["elapsed_ns"]):
                policy = replace(policy, solver=best["solver"])
    outcome = evaluator(policy.solver, apply)
    return {"policy": asdict(policy), "baseline": base, "candidates": candidates,
            "validation": checked, "outcome": outcome,
            "complete": complete(outcome, apply),
            "elapsed_ns": clock()-start}


def compare(incumbent, challenger, episodes, evaluator=evaluate, clock=perf_counter_ns):
    pairs = []
    for i, data in enumerate(episodes):
        policies = (incumbent, challenger) if i % 2 == 0 else (challenger, incumbent)
        results = {p: episode(p, data, evaluator, clock) for p in policies}
        pairs.append({"incumbent": results[incumbent], "challenger": results[challenger]})
    # No promotion on partial completion, ties or a noisy single pair.
    passed = len(pairs) >= 2 and all(
        p["incumbent"]["complete"] and p["challenger"]["complete"]
        and p["incumbent"]["elapsed_ns"] > 0
        and 100*p["challenger"]["elapsed_ns"] <= 95*p["incumbent"]["elapsed_ns"]
        for p in pairs)
    return {"passed": passed, "pairs": pairs}


def run_arm(mode, stages, audit, evaluator=evaluate, clock=perf_counter_ns):
    if mode not in MODES:
        raise ValueError("mode")
    policy = Policy()
    ledger = []
    start = clock()
    for g, (meta_screen, meta_validation, task_episode) in enumerate(stages):
        before = clock()
        prior = policy
        selection = validation = None
        promoted = False
        if mode in ("meta_frozen", "meta_promoted"):
            challenger = (replace(policy, breadth=3-policy.breadth) if g % 2 == 0
                          else replace(policy, direction=-policy.direction))
            selection = compare(policy, challenger, meta_screen, evaluator, clock)
            if selection["passed"]:
                validation = compare(policy, challenger, meta_validation, evaluator, clock)
                if validation["passed"] and mode == "meta_promoted":
                    policy = challenger
                    promoted = True
        meta_ns = clock()-before
        if mode == "direct":
            outcome = evaluator(policy.solver, task_episode[2])
            task = {"policy": asdict(policy), "outcome": outcome}
        else:
            task = episode(policy, task_episode, evaluator, clock)
            policy = Policy(**task["policy"])
        ledger.append({"prior": asdict(prior), "next": asdict(policy),
                       "selection": selection, "validation": validation,
                       "meta_promoted": promoted, "meta_ns": meta_ns, "task": task})
    final = evaluator(policy.solver, audit)
    return {"ledger": ledger, "audit": final, "final_policy": asdict(policy),
            "completed": sum(r["task"]["outcome"]["completed"] for r in ledger),
            "total_ns": clock()-start,
            "meta_ns": sum(r["meta_ns"] for r in ledger)}


def experiment():
    groups = {}
    for seed in (8617,8629,8641):
        def data(offset):
            return (cohort(seed*1000+offset,100,2),
                    cohort(seed*1000+offset+1,100,4),
                    cohort(seed*1000+offset+2,100,16))
        stages = [([data(g*50),data(g*50+3)],
                   [data(g*50+6),data(g*50+9)], data(g*50+12))
                  for g in range(6)]
        audit = cohort(seed*1000+999,120,16)
        trials = [{m: run_arm(m,stages,audit) for m in MODES[i:]+MODES[:i]}
                  for i in range(4)]
        summary = {m: {"median_total_ns": median(t[m]["total_ns"] for t in trials),
                       "completed": [t[m]["completed"] for t in trials],
                       "audit_completed": [t[m]["audit"]["completed"] for t in trials],
                       "promotions": [sum(r["meta_promoted"] for r in t[m]["ledger"]) for t in trials]}
                   for m in MODES}
        groups[str(seed)] = {"stages": stages, "audit": audit,
                             "cohort_sha256": digest([stages,audit]),
                             "trials": trials, "summary": summary}
    return {"schema":"strataloop.meta-promotion.v0.2","groups":groups,
            "rsi_verified":False}


if __name__ == "__main__":
    print(json.dumps(experiment(),sort_keys=True,allow_nan=False))
