"""Transfer the SAT feature grammar to graph coloring, not SAT performance labels.

Compare fresh feature search with an inherited single feature, on equal
target calibration and audit cohorts. Cost counts candidate evaluations;
wall time is observational. No claim of general RSI.
"""
from fractions import Fraction
from statistics import median
from time import perf_counter_ns
from .feature_discovery import expressions, induce, sample
from .related_graph import stream, valid
from .graph_composition import solve_stream
from .sat_probe import digest


def graph_features(tasks):
    changed = distance = union = 0
    for a,b in zip(tasks,tasks[1:]):
        old,new = {tuple(e) for e in a["edges"]},{tuple(e) for e in b["edges"]}
        changed += old != new
        distance += len(old ^ new)
        union += len(old | new)
    return expressions({"change_rate":Fraction(changed,max(1,len(tasks)-1)),
                        "clause_distance":Fraction(distance,max(1,union))})


def observe(tasks):
    trials=[]
    for i in range(4):
        arms={}
        for mode in (("incremental","witness") if i%2==0 else ("witness","incremental")):
            start=perf_counter_ns()
            result=solve_stream(tasks,mode)
            if len(result["rows"]) != len(tasks):
                raise ValueError("incomplete graph rows")
            for task,row in zip(tasks,result["rows"]):
                if row["id"]!=task["id"] or not valid(task,row["coloring"]):
                    raise ValueError("invalid graph certificate")
            arms[mode]={"wall_ns":perf_counter_ns()-start,"rows":result["rows"]}
        trials.append(arms)
    base=median(t["incremental"]["wall_ns"] for t in trials)
    reuse=median(t["witness"]["wall_ns"] for t in trials)
    return {"tasks":tasks,"cohort_sha256":digest(tasks),"trials":trials,
            "baseline_ns":base,"reuse_ns":reuse,
            "beneficial":reuse<base}


def fit_graph(rows, names):
    if not rows:
        raise ValueError("empty calibration")
    candidates=[{"constant":v} for v in (False,True)]
    vectors=[graph_features(r["tasks"]) for r in rows]
    for name in names:
        for threshold in sorted({v[name] for v in vectors})[1:]:
            for increasing in (False,True):
                candidates.append({"feature":name,"threshold":[threshold.numerator,threshold.denominator],
                                   "increasing":increasing})
    def score(rule):
        # Reuse precomputed feature vectors: do not recompute the entire
        # cohort for every candidate. Identical decision semantics.
        if "constant" in rule:
            predictions = [rule["constant"]]*len(rows)
        else:
            threshold = Fraction(*rule["threshold"])
            predictions = [(v[rule["feature"]] >= threshold) == rule["increasing"]
                           for v in vectors]
        return sum(p != r["beneficial"] for p,r in zip(predictions,rows))
    ranked=sorted([(score(c),c) for c in candidates],key=lambda x:(x[0],len(x[1]),str(x[1])))
    return {"rule":ranked[0][1],"errors":ranked[0][0],"candidate_count":len(candidates)}


def predict(rule,tasks):
    if "constant" in rule:
        return rule["constant"]
    return (graph_features(tasks)[rule["feature"]]>=Fraction(*rule["threshold"]))==rule["increasing"]


def assessment(source_rule, arms, fixed_baselines):
    """Conservative research verdict; estimated costs never grant promotion."""
    from math import isfinite
    fresh, inherited = arms["fresh"], arms["inherited"]
    for arm in (fresh,inherited):
        for key in ("cold_estimated_ns","warm_estimated_ns"):
            value=arm[key]
            if type(value) not in (int,float) or not isfinite(value) or value<=0:
                raise ValueError("invalid estimated cost")
        for key,value in (("audit_errors",arm["audit_errors"]),
                          ("candidate_count",arm["fit"]["candidate_count"])):
            if type(value) is not int or value<0:
                raise ValueError("invalid "+key)
    if set(fixed_baselines)!={"always_incremental","always_witness"}:
        raise ValueError("missing fixed baseline")
    if any(type(v) not in (int,float) or not isfinite(v) or v<=0
           for v in fixed_baselines.values()):
        raise ValueError("invalid fixed baseline")
    best_fixed=min(fixed_baselines.values())
    checks={
        "nonconstant_transfer": ("feature" in source_rule and
             inherited["fit"]["rule"].get("feature")==source_rule["feature"]),
        "reduced_search": inherited["fit"]["candidate_count"]<fresh["fit"]["candidate_count"],
        "no_audit_regression": inherited["audit_errors"]<=fresh["audit_errors"],
        "cold_beats_fresh": inherited["cold_estimated_ns"]<=0.95*fresh["cold_estimated_ns"],
        "cold_beats_fixed": inherited["cold_estimated_ns"]<=0.95*best_fixed,
        "warm_beats_fixed": inherited["warm_estimated_ns"]<=0.95*best_fixed,
    }
    return {"checks":checks,"best_fixed_ns":best_fixed,
            "failed":[k for k,v in checks.items() if not v],
            "status":"ESTIMATED_GAIN_CANDIDATE" if all(checks.values()) else "NO_VERIFIED_IMPROVEMENT",
            "execution_authorized":False,"rsi_verified":False}


def experiment():
    start=perf_counter_ns()
    source=[sample(s,p,6,r) for s in (9101,9103) for p in (1,2,3,6)
            for r in ("invert","one_bit")]
    inherited=induce(source)
    source_ns=perf_counter_ns()-start
    calibration_start=perf_counter_ns()
    calibration=[observe(stream(s,r,n=30,turns=16))
                 for s in (10101,10103) for r in ("stable","drift","independent")]
    calibration_ns=perf_counter_ns()-calibration_start
    names=("change_rate","clause_distance","joint_drift","combined_drift")
    chosen=inherited["rule"].get("feature")
    arms={}
    for name,features in (("fresh",names),("inherited",(chosen,) if chosen else ())):
        before=perf_counter_ns()
        fitted=fit_graph(calibration,features)
        arms[name]={"fit":fitted,"fit_ns":perf_counter_ns()-before,
                    "rule_sha256":digest(fitted["rule"])}
    audit=[observe(stream(s,r,n=40,turns=24))
           for s in (11101,11103) for r in ("stable","drift","independent")]
    for name,arm in arms.items():
        rule=arm["fit"]["rule"]
        decision_start=perf_counter_ns()
        decisions=[predict(rule,r["tasks"]) for r in audit]
        arm["decision_ns"]=perf_counter_ns()-decision_start
        arm["audit_errors"]=sum(d!=r["beneficial"] for d,r in zip(decisions,audit))
        arm["policy_ns"]=sum(r["reuse_ns"] if d else r["baseline_ns"] for d,r in zip(decisions,audit))
        arm["cold_estimated_ns"]=(source_ns if name=="inherited" else 0)+calibration_ns+arm["fit_ns"]+arm["decision_ns"]+arm["policy_ns"]
        arm["warm_estimated_ns"]=calibration_ns+arm["fit_ns"]+arm["decision_ns"]+arm["policy_ns"]
    direct_ns=sum(r["baseline_ns"] for r in audit)
    reuse_ns=sum(r["reuse_ns"] for r in audit)
    fixed={"always_incremental":direct_ns,"always_witness":reuse_ns}
    verdict=assessment(inherited["rule"],arms,fixed)
    return {"schema":"strataloop.cross-family-discovery.v3",
            "source":source,"source_fit":inherited,"source_ns":source_ns,
            "calibration":calibration,"calibration_ns":calibration_ns,"audit":audit,"arms":arms,
            "fixed_baselines_ns":fixed,"assessment":verdict,
            "cost_scope":"estimated policy costs from paired observations; not independently timed end-to-end deployment",
            "cold_net_saving_ns":arms["fresh"]["cold_estimated_ns"]-arms["inherited"]["cold_estimated_ns"],
            "warm_net_saving_ns":arms["fresh"]["warm_estimated_ns"]-arms["inherited"]["warm_estimated_ns"],
            "total_ns":perf_counter_ns()-start,
            "status":verdict["status"],
            "rsi_verified":False}


if __name__=="__main__":
    import json
    print(json.dumps(experiment(),sort_keys=True,allow_nan=False))
