"""Actual SQLite policy comparison with measured native SAT fallback.

Fixed synthetic demand traces over pinned external SAT inputs plus small
distinct positive formulas. No prediction, training or promotion claim.
"""
import hashlib
import json
import tempfile
from pathlib import Path
from time import perf_counter_ns
from statistics import median
from .external_dimacs import parse,solve,verify,MAX_BYTES
from .sat_knowledge import SatKnowledge
from .sat_knowledge_lifetime import encode

MODES=("native","digest","lru","cost","cost_gate","direct_gate","direct_native")
GATE_NS=1_000_000
CAPACITY=3

def traces():
    return {
        "hot_shift": [0,1,0,2,0,3,0,1,4,2,4,3,4,1,4,2],
        "cycle": [0,1,2,3,4]*3,
        "rare_costly": [0,2,3,2,4,3,2,1,4,3,2,4,0,3,2,1],
        "stale_expensive": [0,1,0,1]+[2,3,4]*6,
    }

def inputs(raw,sha,miss_raw,miss_sha):
    a,b=parse(raw,sha),parse(miss_raw,miss_sha)
    if a["n"]==b["n"] or min(a["n"],b["n"])<=4:
        raise ValueError("distinct fixture dimensions required")
    return [raw,miss_raw]+[encode({"n":n,"clauses":[[1]]}) for n in (2,3,4)]

def experiment(raw,sha,miss_raw,miss_sha,solver=solve,trial=0):
    if type(trial) is not int or not 0<=trial<16:
        raise ValueError('trial')
    data=inputs(raw,sha,miss_raw,miss_sha)
    tasks=[parse(d,hashlib.sha256(d).hexdigest()) for d in data]
    rows=[]
    for i,(name,trace) in enumerate(traces().items()):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            stores={}
            setup={}
            offset=(i+trial)%len(MODES)
            for mode in MODES[offset:]+MODES[:offset]:
                start=perf_counter_ns()
                if mode not in ("native","direct_native"):
                    stores[mode]=SatKnowledge(root/(mode+".db"),solver=solver,eviction="cost" if mode in ("cost_gate","direct_gate") else mode,capacity=CAPACITY,min_acquisition_ns=GATE_NS if mode in ("cost_gate","direct_gate") else 0,positive_fast_path=mode=="direct_gate")
                setup[mode]=perf_counter_ns()-start
            records={m:[] for m in MODES}
            for j,k in enumerate(trace):
                task=tasks[k]
                offset=(i+j+trial)%len(MODES)
                for mode in MODES[offset:]+MODES[:offset]:
                    start=perf_counter_ns()
                    native_ns=0
                    if mode in ("native","direct_native"):
                        current=parse(data[k],task['sha256'])
                    if mode=="direct_native" and all(c and all(lit>0 for lit in c) for c in current["clauses"]):
                        result={"status":"SAT_VERIFIED","witness":[1]*task["n"],"route":"direct_positive","solver_ns":0}
                    elif mode in ("native","direct_native"):
                        native_start=perf_counter_ns()
                        result=solver(current,conflicts=20000)
                        native_ns=perf_counter_ns()-native_start
                    else:
                        result=stores[mode].solve(data[k],task["sha256"])
                    if result["status"]=="SAT_VERIFIED":
                        if not verify(task,result["witness"]):
                            raise ValueError("invalid certificate")
                    elif result["status"] not in ("UNRESOLVED","UNSAT_UNVERIFIED") or result["witness"] is not None:
                        raise ValueError("invalid solver response")
                    wall=perf_counter_ns()-start
                    records[mode].append({"task":k,"status":result["status"],"route":result.get("route","native"),"wall_ns":wall,"solver_ns":result.get("solver_ns",native_ns),"lookup_ns":result.get("lookup_ns",0),"save_ns":result.get("save_ns",0),"admission_skipped":result.get("admission_skipped",False),"witness":result["witness"]})
            totals={}
            for mode in MODES:
                r=records[mode]
                totals[mode]={"wall_ns":setup[mode]+sum(x["wall_ns"] for x in r),
                              "setup_ns":setup[mode],
                              "verified":sum(x["status"]=="SAT_VERIFIED" for x in r),
                              "native_calls":sum(x["route"]=="native" for x in r),
                              "hits":sum(x["route"] in ("exact","structural") for x in r),
                              "direct_calls":sum(x["route"]=="direct_positive" for x in r),
                              "solver_ns":sum(x["solver_ns"] for x in r),
                              "lookup_ns":sum(x["lookup_ns"] for x in r),
                              "save_ns":sum(x["save_ns"] for x in r),
                              "admissions_skipped":sum(x["admission_skipped"] for x in r),
                              "hits_by_task":{str(k):sum(x["task"]==k and x["route"] in ("exact","structural") for x in r) for k in range(len(tasks))}}
            complete=all(t["verified"]==len(trace) for t in totals.values())
            rows.append({"regime":name,"trace":trace,"records":records,"totals":totals,
                         "complete":complete,
                         "lru_saving_vs_digest_ns":totals["digest"]["wall_ns"]-totals["lru"]["wall_ns"] if complete else None,
                         "cost_saving_vs_digest_ns":totals["digest"]["wall_ns"]-totals["cost"]["wall_ns"] if complete else None,
                         "gate_saving_vs_cost_ns":totals["cost"]["wall_ns"]-totals["cost_gate"]["wall_ns"] if complete else None,
                         "direct_gate_saving_vs_gate_ns":totals["cost_gate"]["wall_ns"]-totals["direct_gate"]["wall_ns"] if complete else None,
                         "direct_gate_saving_vs_direct_native_ns":totals["direct_native"]["wall_ns"]-totals["direct_gate"]["wall_ns"] if complete else None})
    return {"schema":"strataloop.sat-eviction-economics.v5","trial":trial,"rows":rows,
            "tasks":tasks,"capacity":CAPACITY,"gate_ns":GATE_NS,
            "scope":"synthetic demand over two pinned external SAT formulas and three trivial formulas; same process; setup included",
            "selection_authorized":False,"rsi_verified":False}


def summarize_repeats(reports):
    """Paired full-cohort costs; retain every trial including slow outliers."""
    if not reports or len(reports)>16:
        raise ValueError("repeat count")
    if [r["trial"] for r in reports]!=list(range(len(reports))):
        raise ValueError("trial identities")
    names=list(traces())
    summary={}
    for name in names:
        rows=[]
        for r in reports:
            matches=[x for x in r["rows"] if x["regime"]==name]
            if len(matches)!=1 or matches[0]["trace"]!=traces()[name]:
                raise ValueError("cohort mismatch")
            rows.append(matches[0])
        pairs={}
        for base,candidate in (("cost_gate","direct_gate"),("direct_native","direct_gate"),("digest","cost_gate")):
            complete=all(x["totals"][m]["verified"]==len(x["trace"]) for x in rows for m in (base,candidate))
            deltas=[x["totals"][base]["wall_ns"]-x["totals"][candidate]["wall_ns"] for x in rows] if complete else []
            pairs[base+"_vs_"+candidate]={"complete":complete,"paired_saving_ns":deltas,
                "median_saving_ns":median(deltas) if deltas else None,
                "wins":sum(d>0 for d in deltas),"trials":len(rows)}
        summary[name]=pairs
    return {"regimes":summary,"selection_authorized":False,"rsi_verified":False}

def repeat_experiment(raw,sha,miss_raw,miss_sha,repeats=3,solver=solve):
    if type(repeats) is not int or not 1<=repeats<=7:
        raise ValueError("repeats")
    reports=[experiment(raw,sha,miss_raw,miss_sha,solver=solver,trial=i) for i in range(repeats)]
    return {"schema":"strataloop.sat-eviction-repeats.v1","repeats":repeats,
            "reports":reports,"summary":summarize_repeats(reports),
            "scope":"repeated paired synthetic demand, fresh databases, rotated setup and task order; no statistical population claim",
            "selection_authorized":False,"rsi_verified":False}

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("cnf",type=Path)
    p.add_argument("--sha256",required=True)
    p.add_argument("--miss-cnf",type=Path,required=True)
    p.add_argument("--miss-sha256",required=True)
    p.add_argument("--repeats",type=int,default=3)
    a=p.parse_args()
    with a.cnf.open("rb") as f:
        raw=f.read(MAX_BYTES+1)
    with a.miss_cnf.open("rb") as f:
        miss=f.read(MAX_BYTES+1)
    print(json.dumps(repeat_experiment(raw,a.sha256,miss,a.miss_sha256,a.repeats),sort_keys=True,allow_nan=False))
