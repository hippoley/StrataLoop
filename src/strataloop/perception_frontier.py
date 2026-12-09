"""Counterexample-driven perception refinement over verified SAT probes.

Bounded grammar, actual witness checks, disjoint audit. Predicts success of
a particular constant witness, not SAT satisfiability or solver hardness.
No automatic deployment or RSI claim.
"""
from fractions import Fraction
from time import perf_counter_ns
from .external_dimacs import parse,verify

def observe(raw,sha):
    task=parse(raw,sha)
    return {"task":task,"label":verify(task,[1]*task["n"])}

def features(task):
    clauses=task["clauses"]
    return {"n":task["n"],"m":len(clauses),
            "negative_literals":sum(l<0 for c in clauses for l in c),
            "positive_literals":sum(l>0 for c in clauses for l in c),
            "empty_clauses":sum(not c for c in clauses),
            "all_negative_clauses":sum(bool(c) and all(l<0 for l in c) for c in clauses)}

def value(vector,expr):
    if len(expr)==1:
        return Fraction(vector[expr[0]])
    a,op,b=expr
    if op=="+":
        return Fraction(vector[a]+vector[b])
    if op=="-":
        return Fraction(vector[a]-vector[b])
    raise ValueError("expression")

def ambiguity(rows,exprs):
    groups={}
    for r in rows:
        v=features(r["task"])
        key=tuple(value(v,e) for e in exprs)
        counts=groups.setdefault(key,[0,0])
        counts[int(r["label"])]+=1
    return sum(min(c) for c in groups.values())

def predict(rule,task):
    if "constant" in rule:
        return rule["constant"]
    return (value(features(task),rule["expression"])>=Fraction(*rule["threshold"]))==rule["increasing"]

def refine(training,audit,max_candidates=256):
    if type(max_candidates) is not int or not 1<=max_candidates<=4096:
        raise ValueError("candidate budget")
    if not training or not audit or len(training)+len(audit)>256:
        raise ValueError("cohort size")
    # Recompute labels; never trust external claimed success.
    for r in training+audit:
        if type(r["label"]) is not bool or verify(r["task"],[1]*r["task"]["n"])!=r["label"]:
            raise ValueError("label mismatch")
    # Canonical clause order, not byte hash alone, excludes trivial duplicates.
    def identity(r):
        t=r["task"]
        return (t["n"],tuple(sorted(tuple(sorted(c)) for c in t["clauses"])))
    train_ids={identity(r) for r in training}
    audit_ids={identity(r) for r in audit}
    if train_ids & audit_ids:
        raise ValueError("overlapping cohort")
    start=perf_counter_ns()
    base=[("n",),("m",)]
    unknown=ambiguity(training,base)
    baseline={"constant":sum(r["label"] for r in training)*2>=len(training)}
    base_errors=sum(predict(baseline,r["task"])!=r["label"] for r in training)
    keys=list(features(training[0]["task"]))
    expressions=[(k,) for k in keys if (k,) not in base]
    expressions += [(a,op,b) for i,a in enumerate(keys) for b in keys[i+1:] for op in ("+","-")]
    trials=[]
    rounds=[]
    chosen=baseline
    if unknown:
        # Search only in response to observed ambiguity; count real candidates.
        for expr in expressions:
            if len(trials)>=max_candidates:
                break
            values=[value(features(r["task"]),expr) for r in training]
            for threshold in sorted(set(values))[1:]:
                for increasing in (False,True):
                    if len(trials)>=max_candidates:
                        break
                    rule={"expression":expr,"threshold":[threshold.numerator,threshold.denominator],"increasing":increasing}
                    errors=sum(((v>=threshold)==increasing)!=r["label"] for v,r in zip(values,training))
                    trials.append((errors,len(expr),rule))
                if len(trials)>=max_candidates:
                    break
            rounds.append({"expression":expr,"remaining_ambiguity":ambiguity(training,base+[expr]),"candidates_tested":len(trials)})
        if trials:
            best=min(trials,key=lambda t:(t[0],t[1],str(t[2])))
            if best[0]<base_errors:
                chosen=best[2]
    research_ns=perf_counter_ns()-start
    # Frozen candidate evaluated on separate observations only.
    old=sum(predict(baseline,r["task"])!=r["label"] for r in audit)
    new=sum(predict(chosen,r["task"])!=r["label"] for r in audit)
    return {"schema":"strataloop.perception-frontier.v1","initial_ambiguity":unknown,
            "rounds":rounds,"candidate_count":len(trials),"rule":chosen,
            "baseline_audit_errors":old,"candidate_audit_errors":new,
            "research_ns":research_ns,"status":"PREDICTION_IMPROVED_IN_SCOPE" if new<old else "NO_VERIFIED_IMPROVEMENT",
            "economic_benefit_verified":False,"execution_authorized":False,"rsi_verified":False}
