"""Multi-generation frozen policy amortization, with actual deployment timing.

Calibration is paid once. No audit outcomes feed back into the policy.
This tests lifetime economics, not recursive policy improvement.
"""
from time import perf_counter_ns
from statistics import median
from .cross_family_discovery import observe, fit_graph, predict
from .related_graph import stream, valid
from .graph_composition import solve_stream
from .sat_probe import digest

NAMES=("change_rate","clause_distance","joint_drift","combined_drift")
MODES=("incremental","witness","learned")


def deploy(tasks,mode,rule,solver=solve_stream,clock=perf_counter_ns):
    start=clock()
    if mode not in MODES:
        raise ValueError("mode")
    selected=("witness" if predict(rule,tasks) else "incremental") if mode=="learned" else mode
    result=solver(tasks,selected)
    if len(result["rows"])!=len(tasks):
        raise ValueError("incomplete deployment")
    for task,row in zip(tasks,result["rows"]):
        if row["id"]!=task["id"] or not valid(task,row["coloring"]):
            raise ValueError("invalid deployment certificate")
    return {"mode":selected,"elapsed_ns":clock()-start,"rows":result["rows"]}


def summarize(generations,training_ns):
    if type(training_ns) is not int or training_ns<0 or not generations:
        raise ValueError("invalid training cost or empty generations")
    cumulative={m:0 for m in MODES}
    history=[]
    for generation in generations:
        if set(generation)!=set(MODES):
            raise ValueError("missing mode")
        for m in MODES:
            cost=generation[m]
            if type(cost) is not int or cost<=0:
                raise ValueError("invalid measured cost")
            cumulative[m]+=cost
        total=training_ns+cumulative["learned"]
        best=min(cumulative["incremental"],cumulative["witness"])
        history.append({"cumulative_ns":dict(cumulative),"learned_total_ns":total,
                        "best_fixed_ns":best,"net_saving_ns":best-total})
    return {"history":history,"first_break_even":next((i+1 for i,h in enumerate(history)
             if h["net_saving_ns"]>=0),None),
            "positive_final":history[-1]["net_saving_ns"]>0,
            "rsi_verified":False}


def experiment():
    groups={}
    for seed in (12101,12201,12301):
        start=perf_counter_ns()
        calibration=[observe(stream(seed+i,r,n=30,turns=16))
                     for i,r in enumerate(("stable","drift","independent"))]
        fitted=fit_graph(calibration,NAMES)
        training_ns=perf_counter_ns()-start
        rule=fitted["rule"]
        frozen=digest(rule)
        trials=[]
        for repeat in range(3):
            generations=[]
            for generation in range(6):
                tasks=stream(seed+1000+generation,
                             ("stable","drift","independent")[generation%3],
                             n=40,turns=24)
                order=MODES[(repeat+generation)%3:]+MODES[:(repeat+generation)%3]
                results={m:deploy(tasks,m,rule) for m in order}
                generations.append({"tasks":tasks,"cohort_sha256":digest(tasks),"arms":results})
            trials.append({"generations":generations,"summary":summarize(
                [{m:g["arms"][m]["elapsed_ns"] for m in MODES} for g in generations],training_ns)})
        groups[str(seed)]={"calibration":calibration,"training_ns":training_ns,
                          "fit":fitted,"rule_sha256":frozen,"trials":trials,
                          "median_final_saving_ns":median(t["summary"]["history"][-1]["net_saving_ns"] for t in trials)}
    return {"schema":"strataloop.lifetime-economics.v1","groups":groups,
            "scope":"frozen policy; synthetic graph streams; no recursive improvement",
            "rsi_verified":False}


if __name__=="__main__":
    import json
    print(json.dumps(experiment(),sort_keys=True,allow_nan=False))
