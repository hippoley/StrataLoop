"""Bounded evolution of a typed candidate-discovery policy.

No executable generated code. The mutable object is a policy genome,
not just its learned solver ranking. Selection and audit are separate.
"""
import json
from dataclasses import dataclass, asdict, replace
from time import perf_counter_ns
from statistics import median
from .meta_selection import SOLVERS, cohort, evaluate
from .sat_probe import digest


@dataclass(frozen=True)
class Genome:
    ranking: str = "recent"
    exploration: str = "rotate"


def mutate(g):
    return (replace(g, ranking="mean" if g.ranking == "recent" else "recent"),
            replace(g, exploration="least_seen" if g.exploration == "rotate" else "rotate"))


def score(result, n):
    return result["elapsed_ns"] + (n-result["completed"])*1_000_000_000


def discover(g, episodes, evaluator=evaluate):
    history = {s: [] for s in SOLVERS}
    records = []
    start = perf_counter_ns()
    for i,(train,deploy) in enumerate(episodes):
        def rank(s):
            h=history[s]
            return (h[-1] if g.ranking=="recent" else sum(h)/len(h)) if h else float("inf")
        first=min(SOLVERS,key=rank)
        alternatives=[s for s in SOLVERS if s!=first]
        second=(alternatives[i%len(alternatives)] if g.exploration=="rotate"
                else min(alternatives,key=lambda s:len(history[s])))
        results=[evaluator(s,train) for s in (first,second)]
        for r in results:
            history[r["solver"]].append(score(r,len(train)))
        winner=min(results,key=lambda r:score(r,len(train)))["solver"]
        deployed=evaluator(winner,deploy)
        records.append({"search":results,"deploy":deployed,"winner":winner})
    return {"genome":asdict(g),"episodes":records,"elapsed_ns":perf_counter_ns()-start,
            "completed":sum(r["deploy"]["completed"] for r in records),
            "search_completed":sum(x["completed"] for r in records for x in r["search"])}


def fitness(result, episodes):
    return (sum(len(d) for _,d in episodes)-result["completed"],
            2*sum(len(t) for t,_ in episodes)-result["search_completed"],
            result["elapsed_ns"])


def arm(mode, stages, audit, evaluator=evaluate):
    if mode not in ("fixed","evolving","direct"):
        raise ValueError("mode")
    g=Genome()
    ledger=[]
    start=perf_counter_ns()
    for selection,deployment in stages:
        before=g
        contenders=[]
        if mode!="direct":
            # Both search arms evaluate exactly three genomes per stage.
            # Fixed uses the same initial neighborhood every generation.
            anchor=g if mode=="evolving" else Genome()
            contenders=[discover(x,selection,evaluator) for x in (anchor,*mutate(anchor))]
            if mode=="evolving":
                g=Genome(**min(contenders,key=lambda x:fitness(x,selection))["genome"])
        outcome=discover(g,deployment,evaluator) if mode!="direct" else None
        direct=[evaluator("g3",d) for _,d in deployment] if mode=="direct" else []
        ledger.append({"before":asdict(before),"after":asdict(g),"contenders":contenders,
                       "deployment":outcome,"direct":direct})
    total=perf_counter_ns()-start
    if mode=="direct":
        a=[evaluator("g3",d) for _,d in audit]
        final={"elapsed_ns":sum(x["elapsed_ns"] for x in a),
               "completed":sum(x["completed"] for x in a),"direct":a}
    else:
        final=discover(g,audit,evaluator)
    return {"ledger":ledger,"total_ns":total,"audit":final,"final_genome":asdict(g)}


def experiment():
    groups={}
    modes=("direct","fixed","evolving")
    for seed in (1103,1201,1301):
        def episodes(offset,n):
            return [(cohort(seed*1000+offset+i*2,n,3),
                     cohort(seed*1000+offset+i*2+1,n,6)) for i in range(3)]
        stages=[(episodes(g*100,n),episodes(g*100+20,n)) for g,n in enumerate((60,80,100))]
        audit=episodes(900,120)
        trials=[]
        for i in range(3):
            order=modes[i:]+modes[:i]
            trials.append({m:arm(m,stages,audit) for m in order})
        summary={}
        for m in modes:
            a=[t[m] for t in trials]
            summary[m]={"median_total_with_audit_ns":median(x["total_ns"]+x["audit"]["elapsed_ns"] for x in a),
                        "raw_total_with_audit_ns":[x["total_ns"]+x["audit"]["elapsed_ns"] for x in a],
                        "audit_completed":[x["audit"]["completed"] for x in a],
                        "final_genomes":[x["final_genome"] for x in a]}
        groups[str(seed)]={"stages":stages,"audit":audit,"cohort_sha256":digest([stages,audit]),"trials":trials,"summary":summary}
    return {"schema":"strataloop.genome-probe.v0.1","groups":groups,
            "scope":"finite policy genome selection; planted SAT only","rsi_verified":False}


if __name__=="__main__":
    import sys
    r=experiment()
    print(json.dumps({k:v["summary"] for k,v in r["groups"].items()},sort_keys=True),file=sys.stderr)
    print(json.dumps(r,sort_keys=True,allow_nan=False))
