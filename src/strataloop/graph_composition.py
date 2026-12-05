"""Online composition of a verified witness and a persistent SAT solver.

Compare identical implementation with and without reuse. Lazy selectors
are synchronized only when solving, with all inactive selectors negated.
No future tasks, regime labels, or hidden colorings are used for decisions.
"""
import json
from statistics import median
from time import perf_counter_ns
from .related_graph import stream, valid, dsatur, run
from .sat_probe import digest
from .witness_transfer import Graph, transfer

MODES=("incremental","witness","hybrid","repair")


def solve_stream(tasks, mode):
    from pysat.solvers import Solver
    if mode not in MODES[:3]:
        raise ValueError("mode")
    start=perf_counter_ns()
    n=tasks[0]["n"]
    clauses=[]
    for u in range(n):
        vs=[3*u+c+1 for c in range(3)]
        clauses.append(vs)
        clauses.extend([[-vs[i],-vs[j]] for i in range(3) for j in range(i+1,3)])
    selectors={}
    prior=None
    prior_graph=None
    rows=[]
    with Solver(name="g3",bootstrap_with=clauses,incr=True) as solver:
        for task in tasks:
            if task["n"]!=n:
                raise ValueError("variable universe changed")
            graph=Graph(n, tuple(tuple(e) for e in task["edges"]))
            candidate=None
            if mode!="incremental" and prior_graph is not None and prior is not None:
                candidate=transfer(prior_graph, graph, prior, task.get("mapping_from_previous", tuple(range(n))))
            hit=candidate is not None
            repaired=False
            solved=False
            if hit:
                colors=list(candidate)
            else:
                colors=None
                if mode=="hybrid" and prior is not None and "mapping_from_previous" not in task:
                    # Fixed budget proxy: only attempt local repair if at most
                    # two currently conflicting edges. No timing-based oracle.
                    conflicts=sum(prior[u]==prior[v] for u,v in task["edges"])
                    if conflicts<=2:
                        colors=dsatur(task,prior)
                        repaired=colors is not None
                if colors is None:
                    solved=True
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
                    if status is True:
                        positive={v for v in solver.get_model() if v>0}
                        colors=[next(c for c in range(3) if 3*u+c+1 in positive) for u in range(n)]
            if colors is not None and not valid(task,colors):
                raise RuntimeError("invalid coloring")
            rows.append({"id":task["id"],"coloring":colors,"hit":hit,
                         "repaired":repaired,"solved":solved,"selectors":len(selectors)})
            prior=colors
            prior_graph=graph
    return {"elapsed_ns":perf_counter_ns()-start,"rows":rows,
            "completed":sum(r["coloring"] is not None for r in rows)}


def experiment():
    groups={}
    for regime in ("stable","drift","independent"):
        for seed in (7103,7207,7309):
            tasks=stream(seed,regime,turns=64)
            trials=[]
            for i in range(8):
                k=i%4
                order=MODES[k:]+MODES[:k]
                trials.append({m:run(tasks,m) if m=="repair" else solve_stream(tasks,m) for m in order})
            summary={m:{"median_ns":median(t[m]["elapsed_ns"] for t in trials),
                         "raw_ns":[t[m]["elapsed_ns"] for t in trials],
                         "completed":[t[m]["completed"] for t in trials],
                         "hits":[sum(r.get("hit",r.get("reuse_hit",False)) for r in t[m]["rows"]) for t in trials],
                         "sat_calls":[sum(r.get("solved",r.get("sat_fallback",False)) for r in t[m]["rows"]) for t in trials]}
                     for m in MODES}
            groups[f"{regime}:{seed}"]={"tasks":tasks,"cohort_sha256":digest(tasks),"trials":trials,"summary":summary}
    return {"schema":"strataloop.graph-composition.v0.1","groups":groups,"rsi_verified":False}


if __name__=="__main__":
    import sys
    r=experiment()
    print(json.dumps({k:v["summary"] for k,v in r["groups"].items()},sort_keys=True),file=sys.stderr)
    print(json.dumps(r,sort_keys=True,allow_nan=False))
