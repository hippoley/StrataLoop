"""Compare ordered component keys with bounded structural matching.

Each lookup has a global candidate-step budget and a bounded candidate bucket.
Misses fall back to the existing SAT solver. No hidden mapping is consumed.
"""
from collections import OrderedDict
from statistics import median
from time import perf_counter_ns
import json
import random
from .component_composition import ComponentStore, compose, run
from .component_lifetime import workload as base_workload
from .structural_match import signature, reuse
from .witness_transfer import Graph
from .sat_probe import digest

MODES=("native","incremental","ordered","structural")


class StructuralStore(ComponentStore):
    def __init__(self, capacity=256, budget=256):
        super().__init__(capacity)
        if type(budget) is not int or budget<0:
            raise ValueError("budget")
        self.budget=budget
        self.steps=0
        self.structural_hits=0
        self.attempts=0
        self.index={}

    def put(self,graph,colors):
        key=(graph.n,tuple(sorted(graph.edges)))
        evicted=next(iter(self.entries)) if self.capacity and len(self.entries)>=self.capacity and key not in self.entries else None
        super().put(graph,colors)
        if evicted is not None:
            sig=signature(Graph(*evicted))
            bucket=self.index[sig]
            bucket.remove(evicted)
            if not bucket:
                del self.index[sig]
        if key in self.entries:
            bucket=self.index.setdefault(signature(graph),[])
            if key not in bucket:
                bucket.append(key)

    def get(self,graph):
        direct=super().get(graph)
        if direct is not None or graph.n>64 or self.budget==0:
            return direct
        remaining=self.budget
        for key in self.index.get(signature(graph),[])[:8]:
            if remaining<=0:
                break
            self.attempts+=1
            result,steps=reuse(Graph(*key),graph,self.entries[key],remaining)
            self.steps+=steps
            remaining-=steps
            if result is not None:
                self.structural_hits+=1
                self.entries.move_to_end(key)
                return result
        return None


def workload(seed,regime):
    rng=random.Random(seed+999999)
    tasks=base_workload(seed,regime)
    for task in tasks:
        perm=list(range(task["n"]))
        rng.shuffle(perm)
        task["edges"]=sorted([sorted((perm[u],perm[v])) for u,v in task["edges"]])
    return tasks


def run_arm(tasks,mode):
    if mode not in MODES:
        raise ValueError("mode")
    if mode in ("native","incremental"):
        return run(tasks,mode)
    start=perf_counter_ns()
    store=StructuralStore() if mode=="structural" else ComponentStore()
    rows=[]
    for task in tasks:
        graph=Graph(task["n"],tuple(tuple(e) for e in task["edges"]))
        rows.append(dict(compose(graph,store),id=task["id"]))
    return {"elapsed_ns":perf_counter_ns()-start,"rows":rows,
            "completed":sum(r["coloring"] is not None for r in rows),
            "hits":sum(r["hits"] for r in rows),"calls":sum(r["calls"] for r in rows),
            "structural_hits":getattr(store,"structural_hits",0),
            "match_steps":getattr(store,"steps",0),"match_attempts":getattr(store,"attempts",0)}


def experiment():
    groups={}
    for regime in ("related","independent","connected"):
        for seed in (9011,9029,9041):
            tasks=workload(seed,regime)
            trials=[{m:run_arm(tasks,m) for m in MODES[i:]+MODES[:i]} for i in range(4)]
            summary={m:{"median_ns":median(t[m]["elapsed_ns"] for t in trials),
                        "completed":[t[m]["completed"] for t in trials],
                        "hits":[t[m]["hits"] for t in trials],
                        "calls":[t[m]["calls"] for t in trials],
                        "structural_hits":[t[m].get("structural_hits",0) for t in trials],
                        "match_steps":[t[m].get("match_steps",0) for t in trials]}
                     for m in MODES}
            groups[f"{regime}:{seed}"]={"tasks":tasks,"cohort_sha256":digest(tasks),
                                       "trials":trials,"summary":summary}
    return {"schema":"strataloop.structural-reuse.v1","groups":groups,
            "rsi_verified":False,"scope":"bounded graph matching on synthetic permuted workloads"}


if __name__=="__main__":
    print(json.dumps(experiment(),sort_keys=True,allow_nan=False))
