"""Related-graph headroom probe; no novelty or RSI claim."""
import json
import random
from time import perf_counter_ns
from statistics import median
from .sat_probe import digest

MODES = ("native", "fresh_sat", "reuse", "repair")


def stream(seed, regime, n=40, turns=32):
    rng = random.Random(seed)
    hidden = [rng.randrange(3) for _ in range(n)]
    pool = [(u,v) for u in range(n) for v in range(u+1,n)
            if hidden[u]!=hidden[v]]
    edges = set(rng.sample(pool, min(100,len(pool))))
    tasks=[]
    for t in range(turns):
        if t:
            if regime=="independent":
                hidden=[rng.randrange(3) for _ in range(n)]
                pool=[(u,v) for u in range(n) for v in range(u+1,n) if hidden[u]!=hidden[v]]
                edges=set(rng.sample(pool,min(100,len(pool))))
            else:
                k=1 if regime=="stable" else 20
                edges.difference_update(rng.sample(sorted(edges),min(k,len(edges))))
                remaining=sorted(set(pool)-edges)
                edges.update(rng.sample(remaining,min(k,len(remaining))))
        tasks.append({"id":f"{seed}:{regime}:{t}","n":n,"edges":sorted([list(e) for e in edges])})
    return tasks


def valid(task, colors):
    return isinstance(colors,list) and len(colors)==task["n"] and all(
        type(x) is int and 0<=x<3 for x in colors) and all(
        colors[u]!=colors[v] for u,v in task["edges"])


def adjacency(task):
    a=[set() for _ in range(task["n"])]
    for u,v in task["edges"]:
        a[u].add(v)
        a[v].add(u)
    return a


def dsatur(task, prior=None):
    a=adjacency(task)
    colors=[-1]*task["n"] if prior is None else list(prior)
    if prior is not None:
        for u,v in task["edges"]:
            if colors[u]==colors[v] and colors[u]>=0:
                colors[v]=-1
    left={u for u in range(len(a)) if colors[u]<0}
    while left:
        def priority(u):
            return (len({colors[v] for v in a[u] if colors[v]>=0}),len(a[u]),-u)
        u=max(left,key=priority)
        forbidden={colors[v] for v in a[u]}
        choices=[x for x in range(3) if x not in forbidden]
        if not choices:
            return None
        colors[u]=choices[0]
        left.remove(u)
    return colors


def sat(task):
    from pysat.solvers import Solver
    clauses=[]
    for u in range(task["n"]):
        vs=[3*u+c+1 for c in range(3)]
        clauses.append(vs)
        clauses.extend([[-vs[i],-vs[j]] for i in range(3) for j in range(i+1,3)])
    for u,v in task["edges"]:
        clauses.extend([[-(3*u+c+1),-(3*v+c+1)] for c in range(3)])
    with Solver(name="g3",bootstrap_with=clauses) as s:
        s.conf_budget(20000)
        status=s.solve_limited()
        if status is False:
            raise RuntimeError("planted graph reported UNSAT")
        if status is not True:
            return None
        positives={v for v in s.get_model() if v>0}
        return [next(c for c in range(3) if 3*u+c+1 in positives) for u in range(task["n"])]


def run(tasks, mode, fallback=sat):
    if mode not in MODES:
        raise ValueError("mode")
    prior=None
    rows=[]
    start=perf_counter_ns()
    for task in tasks:
        hit=mode in ("reuse","repair") and valid(task,prior)
        used_sat=False
        if hit:
            result=list(prior)
        elif mode=="fresh_sat":
            result=fallback(task)
            used_sat=True
        else:
            result=dsatur(task,prior if mode=="repair" else None)
            if result is None and mode=="repair":
                result=dsatur(task)
            if result is None:
                result=fallback(task)
                used_sat=True
        if result is not None and not valid(task,result):
            raise RuntimeError("invalid coloring")
        changes=None if prior is None or result is None else sum(a!=b for a,b in zip(prior,result))
        rows.append({"id":task["id"],"coloring":result,"reuse_hit":hit,
                     "sat_fallback":used_sat,"recolored":changes})
        prior=result
    return {"elapsed_ns":perf_counter_ns()-start,"rows":rows,
            "completed":sum(r["coloring"] is not None for r in rows),
            "hits":sum(r["reuse_hit"] for r in rows),
            "sat_calls":sum(r["sat_fallback"] for r in rows)}


def experiment():
    groups={}
    for regime in ("stable","drift","independent"):
        for seed in (5101,5209,5303):
            tasks=stream(seed,regime)
            trials=[]
            for i in range(4):
                order=MODES[i:]+MODES[:i]
                trials.append({m:run(tasks,m) for m in order})
            summary={m:{"median_ns":median(t[m]["elapsed_ns"] for t in trials),
                        "raw_ns":[t[m]["elapsed_ns"] for t in trials],
                        "completed":[t[m]["completed"] for t in trials],
                        "hits":[t[m]["hits"] for t in trials],
                        "sat_calls":[t[m]["sat_calls"] for t in trials]} for m in MODES}
            groups[f"{regime}:{seed}"]={"tasks":tasks,"cohort_sha256":digest(tasks),
                                        "trials":trials,"summary":summary}
    return {"schema":"strataloop.related-graph.v0.1","groups":groups,"rsi_verified":False}


if __name__=="__main__":
    import sys
    r=experiment()
    print(json.dumps({k:v["summary"] for k,v in r["groups"].items()},sort_keys=True),file=sys.stderr)
    print(json.dumps(r,sort_keys=True,allow_nan=False))
