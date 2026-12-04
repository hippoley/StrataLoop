"""Recheck lifetime reports without calling the producer's summary function.

Reported timing is not authenticated. This is an internal consistency and
certificate check, not independent experimental reproduction.
"""
from statistics import median
from .sat_probe import digest
from .witness_transfer import Graph
from .cross_family_discovery import predict, fit_graph
from .related_graph import stream

MODES=("incremental","witness","learned")
SEEDS=(12101,12201,12301)
NAMES=("change_rate","clause_distance","joint_drift","combined_drift")

def require(ok,message):
    if not ok:
        raise ValueError(message)

def verify_calibration(seed, group):
    rows=group["calibration"]
    require(len(rows)==3,"calibration coverage")
    count=0
    measured=0
    for i,(row,regime) in enumerate(zip(rows,("stable","drift","independent"))):
        tasks=row["tasks"]
        expected=stream(seed+i,regime,n=30,turns=16)
        require(tasks==expected and digest(tasks)==row["cohort_sha256"],"calibration cohort")
        require(len(row["trials"])==4,"calibration repeat coverage")
        graphs=[Graph(t["n"],tuple(tuple(e) for e in t["edges"])) for t in tasks]
        costs={"incremental":[],"witness":[]}
        for trial in row["trials"]:
            require(set(trial)==set(costs),"calibration arm coverage")
            for mode in costs:
                arm=trial[mode]
                cost=arm["wall_ns"]
                require(type(cost) is int and cost>0,"calibration cost")
                measured+=cost
                costs[mode].append(cost)
                require(len(arm["rows"])==len(tasks),"calibration row coverage")
                for task,graph,result in zip(tasks,graphs,arm["rows"]):
                    require(result["id"]==task["id"] and graph.accepts(result["coloring"]),
                            "calibration certificate")
                    count+=1
        base,reuse=median(costs["incremental"]),median(costs["witness"])
        require(row["baseline_ns"]==base and row["reuse_ns"]==reuse,"calibration median")
        require(row["beneficial"] is (reuse<base),"calibration label")
    require(group["training_ns"]>=measured,"training cost below measured calibration")
    require(group["fit"]==fit_graph(rows,NAMES),"calibration fit mismatch")
    return count

def verify_report(report):
    require(report["schema"]=="strataloop.lifetime-economics.v1","schema")
    require(report["rsi_verified"] is False,"unsupported RSI claim")
    require(set(report["groups"])=={str(s) for s in SEEDS},"seed coverage")
    count=0
    calibration_count=0
    findings={}
    for seed in SEEDS:
        group=report["groups"][str(seed)]
        training=group["training_ns"]
        require(type(training) is int and training>=0,"training cost")
        calibration_count+=verify_calibration(seed,group)
        rule=group["fit"]["rule"]
        require(digest(rule)==group["rule_sha256"],"rule digest")
        require(len(group["trials"])==3,"repeat coverage")
        finals=[]
        for trial in group["trials"]:
            require(len(trial["generations"])==6,"generation coverage")
            totals={m:0 for m in MODES}
            history=[]
            for i,g in enumerate(trial["generations"]):
                tasks=g["tasks"]
                expected=stream(seed+1000+i,("stable","drift","independent")[i%3],
                                n=40,turns=24)
                require(tasks==expected and digest(tasks)==g["cohort_sha256"],"cohort binding")
                require(set(g["arms"])==set(MODES),"arm coverage")
                graphs=[Graph(t["n"],tuple(tuple(e) for e in t["edges"])) for t in tasks]
                for mode in MODES:
                    arm=g["arms"][mode]
                    selected=("witness" if predict(rule,tasks) else "incremental") if mode=="learned" else mode
                    require(arm["mode"]==selected,"execution selection")
                    cost=arm["elapsed_ns"]
                    require(type(cost) is int and cost>0,"deployment cost")
                    totals[mode]+=cost
                    require(len(arm["rows"])==len(tasks),"row coverage")
                    for task,graph,row in zip(tasks,graphs,arm["rows"]):
                        require(row["id"]==task["id"] and graph.accepts(row["coloring"]),"certificate")
                        count+=1
                best=min(totals["incremental"],totals["witness"])
                total=training+totals["learned"]
                history.append({"cumulative_ns":dict(totals),"learned_total_ns":total,
                                "best_fixed_ns":best,"net_saving_ns":best-total})
            summary={"history":history,
                     "first_break_even":next((i+1 for i,h in enumerate(history) if h["net_saving_ns"]>=0),None),
                     "positive_final":history[-1]["net_saving_ns"]>0,"rsi_verified":False}
            require(trial["summary"]==summary,"summary mismatch")
            finals.append(history[-1]["net_saving_ns"])
        require(group["median_final_saving_ns"]==median(finals),"median mismatch")
        findings[str(seed)]=median(finals)
    return {"schema":"strataloop.lifetime-audit.v1","verified_deployment_certificates":count,
            "median_final_saving_ns":findings,"report_sha256":digest(report),
            "timing_authenticated":False,"calibration_verified":True,
            "verified_calibration_certificates":calibration_count,
            "execution_authorized":False,"rsi_verified":False}

if __name__=="__main__":
    import argparse,json
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("report",type=Path)
    a=p.parse_args()
    print(json.dumps(verify_report(json.loads(a.report.read_text())),sort_keys=True,allow_nan=False))
