"""Graph coloring SAT transfer control, using the existing solver portfolio.

Planted 3-colorable graphs; the hidden coloring is never passed to solvers.
Compare direct and one-shot on separate graph instances. Verify decoded
coloring independently of the CNF witness checker.
"""
import json
import random
from statistics import median
from .amortization import run
from .sat_probe import digest


def graph(seed, n):
    rng = random.Random(seed)
    hidden = [rng.randrange(3) for _ in range(n)]
    edges = [[u,v] for u in range(n) for v in range(u+1,n)
             if hidden[u] != hidden[v] and rng.random() < min(1, 7/n)]
    clauses = []
    for u in range(n):
        vs = [3*u+c+1 for c in range(3)]
        clauses.append(vs)
        clauses.extend([[-vs[i],-vs[j]] for i in range(3) for j in range(i+1,3)])
    for u,v in edges:
        clauses.extend([[-(3*u+c+1),-(3*v+c+1)] for c in range(3)])
    return {"id":str(seed),"n":3*n,"clauses":clauses,"edges":edges,"vertices":n}


def valid_coloring(task,witness):
    if not isinstance(witness,list) or len(witness)!=task["n"]:
        return False
    colors=[]
    for u in range(task["vertices"]):
        a=witness[3*u:3*u+3]
        if any(type(x) is not int or x not in (0,1) for x in a) or sum(a)!=1:
            return False
        colors.append(a.index(1))
    return all(colors[u]!=colors[v] for u,v in task["edges"])


def experiment():
    groups={}
    for seed in (4103,4201,4303):
        calibration=[graph(seed*1000+i,40) for i in range(6)]
        batches=[[graph(seed*1000+100+b*8+i,40) for i in range(8)] for b in range(16)]
        trials=[]
        for i in range(6):
            modes=("direct","one_shot") if i%2==0 else ("one_shot","direct")
            trial={m:run(m,calibration,batches) for m in modes}
            for arm in trial.values():
                for batch,row in zip(batches,arm["batches"],strict=True):
                    for task,r in zip(batch,row["deployment"]["rows"],strict=True):
                        if task["id"]!=r["id"] or (r["witness"] is not None and not valid_coloring(task,r["witness"])):
                            raise RuntimeError("invalid graph certificate or coverage")
            trials.append(trial)
        groups[str(seed)]={"calibration":calibration,"batches":batches,"cohort_sha256":digest([calibration,batches]),
                           "trials":trials,"summary":{m:{"median_total_ns":median(t[m]["total_ns"] for t in trials),
                           "completed":[t[m]["completed"] for t in trials],
                           "raw_ns":[t[m]["total_ns"] for t in trials]} for m in ("direct","one_shot")}}
    return {"schema":"strataloop.graph-transfer.v0.1","groups":groups,"scope":"synthetic planted graph coloring encoded as SAT","rsi_verified":False}


if __name__=="__main__":
    import sys
    result=experiment()
    print(json.dumps({k:v["summary"] for k,v in result["groups"].items()},sort_keys=True),file=sys.stderr)
    print(json.dumps(result,sort_keys=True,allow_nan=False))
