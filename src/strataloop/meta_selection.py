"""Bounded SAT algorithm-selection experiment, not a claim of RSI.

The mutable learner is an ordering of solver candidates. Each generation
evaluates two candidates; the adaptive arm moves the winner to the front.
Both arms pay for search and deployment. Final audit is read-only.
"""
import json
import random
from time import perf_counter_ns
from .sat_probe import digest, check

SOLVERS = ("g3", "m22", "mgh", "g4")


def cohort(seed, n, count=4):
    rng = random.Random(seed)
    tasks = []
    for i in range(count):
        witness = [rng.randrange(2) for _ in range(n)]
        clauses = []
        for _ in range(int(4.2 * n)):
            clause = [v * rng.choice((-1, 1)) for v in rng.sample(range(1,n+1), 3)]
            if not any(bool(witness[abs(v)-1]) == (v>0) for v in clause):
                clause[0] = -clause[0]
            clauses.append(clause)
        tasks.append({"id": f"{seed}:{i}", "n":n, "clauses":clauses})
    return tasks


def evaluate(name, tasks):
    from pysat.solvers import Solver
    start = perf_counter_ns()
    rows = []
    for task in tasks:
        with Solver(name=name, bootstrap_with=task["clauses"]) as solver:
            solver.conf_budget(20000)
            status = solver.solve_limited()
            stats = solver.accum_stats()
            if status is False:
                raise RuntimeError("planted SAT reported UNSAT")
            witness = None
            if status is True:
                m = {abs(v):int(v>0) for v in solver.get_model()}
                witness = [m.get(i,0) for i in range(1,task["n"]+1)]
                if not check(task,witness)[0]:
                    raise RuntimeError("invalid SAT witness")
            rows.append({"id":task["id"],"witness":witness,"stats":stats})
    return {"solver":name,"elapsed_ns":perf_counter_ns()-start,"rows":rows,
            "completed":sum(r["witness"] is not None for r in rows),
            "conflicts":sum(r["stats"]["conflicts"] for r in rows)}


def run_arm(adaptive, schedule, audit, evaluator=evaluate):
    order = list(SOLVERS)
    generations = []
    start = perf_counter_ns()
    for g,(train, deploy) in enumerate(schedule):
        # Fixed learner uses the same rotating pair schedule, adaptive learner
        # retains its latest winner and explores the remaining candidates.
        if adaptive:
            candidates = [order[0], order[1]]
        else:
            candidates = [SOLVERS[g%4],SOLVERS[(g+1)%4]]
        results = [evaluator(name,train) for name in candidates]
        winner = min(results,key=lambda r:(-r["completed"],r["elapsed_ns"]))["solver"]
        deployed = evaluator(winner,deploy)
        if adaptive:
            loser = next(x for x in candidates if x!=winner)
            order = [winner]+[x for x in order if x not in candidates]+[loser]
        generations.append({"candidates":candidates,"search":results,"deployed":deployed,
                            "next_order":list(order)})
    total = perf_counter_ns()-start
    # Audit cannot change the learner. Charge separately and expose it.
    final = evaluator(generations[-1]["deployed"]["solver"],audit)
    return {"generations":generations,"total_ns":total,"audit":final,
            "final_order":order}


def experiment():
    groups={}
    for seed in (701,809,907):
        schedule=[(cohort(seed*100+g*2,n),cohort(seed*100+g*2+1,n,8))
                  for g,n in enumerate((40,60,80,100))]
        audit=cohort(seed*100+99,120,8)
        arms={}
        for adaptive in ((False,True) if seed!=809 else (True,False)):
            arms["adaptive" if adaptive else "fixed"]=run_arm(adaptive,schedule,audit)
        groups[str(seed)]={"schedule":schedule,"audit_tasks":audit,
                           "cohort_sha256":digest([schedule,audit]),"arms":arms}
    return {"schema":"strataloop.meta-selection-probe.v0.1","groups":groups,
            "scope":"bounded algorithm selection on planted SAT",
            "rsi_verified":False}


if __name__=="__main__":
    import sys
    result=experiment()
    summary={k:{m:{"total_ns":a["total_ns"],"audit_ns":a["audit"]["elapsed_ns"],
                   "audit_completed":a["audit"]["completed"],
                   "winners":[g["deployed"]["solver"] for g in a["generations"]]}
                for m,a in v["arms"].items()} for k,v in result["groups"].items()}
    print(json.dumps(summary,sort_keys=True),file=sys.stderr)
    print(json.dumps(result,sort_keys=True,allow_nan=False))
