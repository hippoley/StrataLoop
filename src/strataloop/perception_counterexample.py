"""Bounded active counterexamples for perception rules, not new SAT theory.

The oracle is the existing witness verifier. Search uses deterministic
formula edits; final audit is supplied separately and never guides edits.
"""
import hashlib
from time import perf_counter_ns
from .perception_frontier import observe,predict,refine

def identity(task):
    return (task["n"],tuple(sorted(tuple(sorted(c)) for c in task["clauses"])))

def row(n,clauses):
    raw=("p cnf %d %d\n"%(n,len(clauses))+"".join(" ".join(map(str,c))+" 0\n" for c in clauses)).encode()
    return observe(raw,hashlib.sha256(raw).hexdigest())

def mutations(task):
    n=task["n"]
    clauses=task["clauses"]
    # Interleave local changes with boundary probes; no oracle labels used.
    yield n,clauses+[[]]
    yield n,clauses+[[-1]]
    yield n,clauses+[[1]]
    for i,c in enumerate(clauses):
        yield n,clauses[:i]+[[]]+clauses[i+1:]
        for j,lit in enumerate(c):
            yield n,clauses[:i]+[c[:j]+[-lit]+c[j+1:]]+clauses[i+1:]
            yield n,clauses[:i]+[c[:j]+c[j+1:]]+clauses[i+1:]

def search(rule,seeds,excluded=(),budget=16):
    if type(budget) is not int or not 0<=budget<=128:
        raise ValueError("probe budget")
    if not seeds or len(seeds)>64:
        raise ValueError("seed count")
    seen=set(excluded)|{identity(r["task"]) for r in seeds}
    probes=[]
    # Round robin across seed tasks, including failed hypotheses.
    generators=[iter(mutations(r["task"])) for r in seeds]
    # Count proposed mutations as well as actual oracle calls to bound
    # duplicate-heavy search.
    proposals=0
    limit=budget*4
    while generators and len(probes)<budget and proposals<limit:
        active=[]
        for g in generators:
            if len(probes)>=budget or proposals>=limit:
                break
            try:
                n,clauses=next(g)
            except StopIteration:
                continue
            active.append(g)
            proposals+=1
            key=identity({"n":n,"clauses":clauses})
            if key in seen:
                continue
            seen.add(key)
            r=row(n,clauses)
            probes.append({"observation":r,"prediction":predict(rule,r["task"]),
                           "counterexample":predict(rule,r["task"])!=r["label"]})
        generators=active
    return {"probes":probes,"proposals":proposals,"oracle_calls":len(probes),
            "counterexamples":sum(p["counterexample"] for p in probes),
            "exhaustive":False}

def evolve(training,validation,audit,rounds=2,budget=8,extra_excluded=()):
    if type(rounds) is not int or not 1<=rounds<=4:
        raise ValueError("rounds")
    if type(budget) is not int or not 1<=budget<=16:
        raise ValueError("budget")
    if not training or not validation or not audit or sum(map(len,(training,validation,audit)))>128:
        raise ValueError("cohort size")
    ids=[{identity(r["task"]) for r in group} for group in (training,validation,audit)]
    if any(ids[i]&ids[j] for i,j in ((0,1),(0,2),(1,2))):
        raise ValueError("overlap")
    # Audit labels are not consulted until after the final rule is frozen.
    start=perf_counter_ns()
    pool=list(training)
    initial=refine(pool,validation)["rule"]
    rule=initial
    history=[]
    excluded=ids[1]|ids[2]|set(extra_excluded)
    for _ in range(rounds):
        result=search(rule,pool[:64],excluded,budget)
        new=[p["observation"] for p in result["probes"]]
        if not new:
            break
        pool.extend(new)
        candidate=refine(pool,validation)["rule"]
        history.append({"before":rule,"candidate":candidate,
                        "search":result})
        rule=candidate
        if not result["counterexamples"]:
            break
    frozen_ns=perf_counter_ns()-start
    # Validate audit labels with the actual oracle, after fitting ends.
    from .external_dimacs import verify
    for r in audit:
        if type(r["label"]) is not bool or verify(r["task"],[1]*r["task"]["n"])!=r["label"]:
            raise ValueError("audit label mismatch")
    old=sum(predict(initial,r["task"])!=r["label"] for r in audit)
    new=sum(predict(rule,r["task"])!=r["label"] for r in audit)
    return {"schema":"strataloop.perception-counterexample.v1",
            "initial_rule":initial,"frozen_rule":rule,"history":history,
            "initial_errors":old,"final_errors":new,"audit_count":len(audit),
            "research_ns":frozen_ns,"total_ns":perf_counter_ns()-start,
            "status":"PREDICTION_IMPROVED_IN_SCOPE" if new<old else "NO_VERIFIED_IMPROVEMENT",
            "execution_authorized":False,"economic_benefit_verified":False,"rsi_verified":False}
