"""Online activation-literal incremental SAT control for related graphs.

No future edge set or planted coloring is supplied to the solver.
All previously seen edges are explicitly enabled or disabled each turn.
"""
import json
from statistics import median
from time import perf_counter_ns
from .related_graph import stream, run, valid
from .sat_probe import digest


def incremental(tasks):
    from pysat.solvers import Solver
    start=perf_counter_ns()
    rows=[]
    n=tasks[0]["n"]
    clauses=[]
    for u in range(n):
        vs=[3*u+c+1 for c in range(3)]
        clauses.append(vs)
        clauses.extend([[-vs[i],-vs[j]] for i in range(3) for j in range(i+1,3)])
    selectors={}
    with Solver(name="g3",bootstrap_with=clauses,incr=True) as solver:
        for task in tasks:
            if task["n"]!=n:
                raise ValueError("variable universe changed")
            active={tuple(e) for e in task["edges"]}
            for u,v in sorted(active-set(selectors)):
                a=3*n+len(selectors)+1
                selectors[(u,v)]=a
                for c in range(3):
                    solver.add_clause([-a,-(3*u+c+1),-(3*v+c+1)])
            assumptions=[a if e in active else -a for e,a in selectors.items()]
            solver.conf_budget(20000)
            status=solver.solve_limited(assumptions=assumptions)
            if status is False:
                raise RuntimeError("planted graph reported UNSAT")
            colors=None
            if status is True:
                positive={v for v in solver.get_model() if v>0}
                colors=[next(c for c in range(3) if 3*u+c+1 in positive) for u in range(n)]
                if not valid(task,colors):
                    raise RuntimeError("invalid coloring")
            rows.append({"id":task["id"],"coloring":colors,"selectors":len(selectors)})
    return {"elapsed_ns":perf_counter_ns()-start,"rows":rows,
            "completed":sum(r["coloring"] is not None for r in rows)}


def experiment():
    groups={}
    modes=("fresh_sat","reuse","repair","incremental")
    for regime in ("stable","drift","independent"):
        for seed in (6101,6203,6301):
            tasks=stream(seed,regime)
            trials=[]
            for i in range(4):
                order=modes[i:]+modes[:i]
                trials.append({m:incremental(tasks) if m=="incremental" else run(tasks,m) for m in order})
            groups[f"{regime}:{seed}"]={"tasks":tasks,"cohort_sha256":digest(tasks),
                "trials":trials,"summary":{m:{"median_ns":median(t[m]["elapsed_ns"] for t in trials),
                 "completed":[t[m]["completed"] for t in trials],
                 "raw_ns":[t[m]["elapsed_ns"] for t in trials]} for m in modes}}
    return {"schema":"strataloop.graph-incremental.v0.1","groups":groups,"rsi_verified":False}


if __name__=="__main__":
    import sys
    r=experiment()
    print(json.dumps({k:v["summary"] for k,v in r["groups"].items()},sort_keys=True),file=sys.stderr)
    print(json.dumps(r,sort_keys=True,allow_nan=False))
