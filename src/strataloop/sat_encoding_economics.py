"""Paired SAT re-encoding economics; external source, derived target encodings.

Warm measurements include lookup, matching, verification, and fallback.
Cold estimates add measured source acquisition to cache arms. Fixture
construction is shared setup, not measured policy work. No RSI promotion.
"""
from hashlib import sha256
from random import Random
from statistics import median
from time import perf_counter_ns
from .external_dimacs import parse,solve,verify
from .scoped_sat import digest,transfer_encoding_witness
from .sat_encoding_match import discover_mapping

MODES=("native","exact","known","discovered")
STRONG_MODES=("native","native_m22","native_g4","exact","known","discovered","native_portfolio","native_portfolio_full")

def portfolio(task,conflicts=20000,full=False,solver=solve):
    """Predeclared serial portfolio; track requested and observed conflicts.

    Backend budgets are requests, not hard wall-clock caps. An overshoot
    consumes the remaining allocation and invalidates strict budget parity.
    The full arm is deliberately given three times the requested budget.
    """
    if type(conflicts) is not int or not 3<=conflicts<=1000000 or type(full) is not bool:
        raise ValueError("portfolio budget")
    remaining=conflicts*(3 if full else 1)
    attempts=[]
    for i,name in enumerate(("g3","m22","g4")):
        if remaining<=0:
            break
        limit=min(conflicts,remaining) if full else remaining//(3-i)
        if limit<=0:
            continue
        r=solver(task,conflicts=limit,solver_name=name)
        spent=r["solver_stats"]["conflicts"]
        if type(spent) is not int or spent<0:
            raise ValueError("invalid conflict accounting")
        if r["status"] not in ("SAT_VERIFIED","UNRESOLVED","UNSAT_UNVERIFIED"):
            raise ValueError("invalid solver status")
        if r["status"]=="SAT_VERIFIED":
            if not verify(task,r["witness"]):
                raise ValueError("invalid portfolio witness")
        elif r["witness"] is not None:
            raise ValueError("unexpected witness")
        attempts.append({"solver":name,"requested_conflicts":limit,
                         "observed_conflicts":spent,"status":r["status"]})
        remaining-=spent
        if r["status"]!="UNRESOLVED":
            break
    if not attempts:
        raise ValueError("no portfolio attempt")
    return {**r,"portfolio_attempts":attempts,
            "total_conflict_budget":conflicts*(3 if full else 1),
            "observed_conflicts":sum(a["observed_conflicts"] for a in attempts),
            "budget_overshot":remaining<0}


def reencode(task,seed):
    rng=Random(seed)
    n=task["n"]
    mapping=list(range(1,n+1))
    rng.shuffle(mapping)
    clauses=[[mapping[abs(x)-1] if x>0 else -mapping[abs(x)-1] for x in c]
             for c in task["clauses"]]
    for c in clauses:
        rng.shuffle(c)
    rng.shuffle(clauses)
    target={"n":n,"clauses":clauses,"sha256":digest({"n":n,"clauses":clauses})}
    return target,mapping

def measure(task,target,source_witness,mapping,mode,solver=solve,matcher=discover_mapping):
    if mode not in MODES:
        raise ValueError("mode")
    start=perf_counter_ns()
    witness=None
    discovery=None
    reuse="NOT_ATTEMPTED"
    if mode=="exact":
        cache={digest({"n":task["n"],"clauses":task["clauses"]}):source_witness}
        witness=cache.get(digest({"n":target["n"],"clauses":target["clauses"]}))
        reuse="HIT" if witness is not None else "MISS"
    elif mode in ("known","discovered"):
        chosen=mapping
        if mode=="discovered" and task["n"]==target["n"]:
            discovery=matcher(task["n"],task["clauses"],target["clauses"])
            chosen=discovery["mapping"] if discovery["status"]=="EQUIVALENT_ENCODING" else None
        if task["n"]!=target["n"]:
            chosen=None
        if chosen is not None:
            witness=transfer_encoding_witness(task["n"],task["clauses"],target["clauses"],
                                              chosen,source_witness)["witness"]
        reuse="HIT" if witness is not None else "MISS"
    fallback=witness is None
    result={}
    if fallback:
        result=solver(target)
        status,witness=result["status"],result["witness"]
    else:
        status="SAT_VERIFIED"
    if status=="SAT_VERIFIED" and not verify(target,witness):
        raise ValueError("invalid target certificate")
    if status not in ("SAT_VERIFIED","UNSAT_UNVERIFIED","UNRESOLVED") or (status!="SAT_VERIFIED" and witness is not None):
        raise ValueError("invalid solver response")
    return {"status":status,"witness":witness,"reuse":reuse,"fallback":fallback,
            "discovery":discovery,"elapsed_ns":perf_counter_ns()-start,
            "solver_stats":result.get("solver_stats"),
            "portfolio_attempts":result.get("portfolio_attempts"),
            "total_conflict_budget":result.get("total_conflict_budget",result.get("conflict_budget")),
            "observed_conflicts":result.get("observed_conflicts",(result.get("solver_stats") or {}).get("conflicts")),
            "budget_overshot":result.get("budget_overshot",False)}

def coverage_comparison(rows,source_ns):
    """Whole-batch pairwise diagnostics; no post-hoc successful-row filtering."""
    if not rows or type(source_ns) is not int or source_ns<0:
        raise ValueError("invalid batch")
    statuses=("SAT_VERIFIED","UNSAT_UNVERIFIED","UNRESOLVED")
    coverage={}
    costs={}
    for mode in STRONG_MODES:
        arm=[row["arms"][mode] for row in rows]
        if any(x["status"] not in statuses or type(x["elapsed_ns"]) is not int or x["elapsed_ns"]<=0 for x in arm):
            raise ValueError("invalid arm evidence")
        coverage[mode]={s:sum(x["status"]==s for x in arm) for s in statuses}
        coverage[mode]["complete"]=coverage[mode]["SAT_VERIFIED"]==len(rows)
        costs[mode]=sum(x["elapsed_ns"] for x in arm)+(0 if mode.startswith("native") else source_ns)
    pairs={}
    for mode in (m for m in STRONG_MODES if m!="discovered"):
        complete=coverage[mode]["complete"] and coverage["discovered"]["complete"]
        pairs[mode]={"comparable":complete,
                     "cold_saving_ns":costs[mode]-costs["discovered"] if complete else None}
    return {"coverage":coverage,"whole_batch_pairs":pairs,
            "unresolved_rows":[{"seed":r["seed"],"regime":r["regime"],
                               "statuses":{m:r["arms"][m]["status"] for m in STRONG_MODES}}
                               for r in rows if any(r["arms"][m]["status"]!="SAT_VERIFIED" for m in STRONG_MODES)],
            "all_arms_complete":all(v["complete"] for v in coverage.values()),
            "selection_authorized":False}


def experiment(raw,expected_sha256,repeats=8,miss_raw=None,miss_sha256=None):
    if type(repeats) is not int or not 1<=repeats<=8:
        raise ValueError("repeats")
    task=parse(raw,expected_sha256)
    start=perf_counter_ns()
    source=solve(task)
    source_ns=perf_counter_ns()-start
    if source["status"]!="SAT_VERIFIED" or not verify(task,source["witness"]):
        return {"schema":"strataloop.sat-encoding-economics.v1","source":source,
                "status":"SOURCE_UNRESOLVED","comparable":False,"rsi_verified":False}
    miss=parse(miss_raw,miss_sha256) if miss_raw is not None else None
    modes=STRONG_MODES
    rows=[]
    for i in range(repeats):
        target,mapping=reencode(task,72101+i)
        regime="reencoded"
        if miss is not None and i%3==2:
            target,mapping=reencode(miss,72101+i)
            regime="independent_source"
        order=modes[i%len(modes):]+modes[:i%len(modes)]
        arms={}
        for m in order:
            if m in ("native_portfolio","native_portfolio_full"):
                arms[m]=measure(task,target,source["witness"],None,"native",
                                solver=lambda f:portfolio(f,full=m=="native_portfolio_full"))
            elif m in ("native_m22","native_g4"):
                name={"native_m22":"m22","native_g4":"g4"}[m]
                arms[m]=measure(task,target,source["witness"],None,"native",
                                solver=lambda f:solve(f,solver_name=name))
            else:
                arms[m]=measure(task,target,source["witness"],mapping if regime=="reencoded" else None,m)
        rows.append({"seed":72101+i,"regime":regime,"target":target,"order":list(order),"arms":arms})
    comparable=all(v["status"]=="SAT_VERIFIED" for row in rows for v in row["arms"].values())
    warm={m:median(r["arms"][m]["elapsed_ns"] for r in rows) for m in modes}
    total={m:sum(r["arms"][m]["elapsed_ns"] for r in rows)+(0 if m.startswith("native") else source_ns) for m in modes}
    return {"schema":"strataloop.sat-encoding-economics.v3","status":"MEASURED",
            "source":source,"source_acquisition_ns":source_ns,"rows":rows,
            "completion_diagnostics":coverage_comparison(rows,source_ns),
            "warm_median_ns":warm,"cold_batch_ns":total,"comparable":comparable,
            "discovered_hits":sum(r["arms"]["discovered"]["reuse"]=="HIT" for r in rows),
            "cold_saving_vs_native_ns":total["native"]-total["discovered"] if comparable else None,
            "cold_saving_vs_exact_ns":total["exact"]-total["discovered"] if comparable else None,
            "cold_saving_vs_best_fixed_native_ns":min(total[m] for m in modes if m in ("native","native_m22","native_g4"))-total["discovered"] if comparable else None,
            "best_fixed_native":min((m for m in modes if m in ("native","native_m22","native_g4")),key=lambda m:total[m]) if comparable else None,
            "independent_source_sha256":miss_sha256 if miss is not None else None,
            "miss_targets":sum(r["regime"]=="independent_source" for r in rows),
            "scope":"derived permutations of pinned source and optional independent CNF; no family generalization",
            "portfolio_budget_note":"native_portfolio requests 20000 total observed-conflict allowance; native_portfolio_full allows 60000; backend overshoot is reported, not hidden",
            "portfolio_budget_rows":[{"seed":r["seed"],"arms":{m:{k:r["arms"][m][k] for k in ("portfolio_attempts","observed_conflicts","total_conflict_budget","budget_overshot")} for m in ("native_portfolio","native_portfolio_full")}} for r in rows],
            "known_mapping_cost_excluded":True,"execution_authorized":False,"rsi_verified":False}

if __name__=="__main__":
    import argparse,json
    from pathlib import Path
    from .external_dimacs import MAX_BYTES
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("cnf",type=Path)
    p.add_argument("--sha256",required=True)
    p.add_argument("--miss-cnf",type=Path)
    p.add_argument("--miss-sha256")
    a=p.parse_args()
    miss_raw=None
    if a.miss_cnf:
        with a.miss_cnf.open("rb") as f:
            miss_raw=f.read(MAX_BYTES+1)
    with a.cnf.open("rb") as f:
        print(json.dumps(experiment(f.read(MAX_BYTES+1),a.sha256,miss_raw=miss_raw,miss_sha256=a.miss_sha256),sort_keys=True,allow_nan=False))
