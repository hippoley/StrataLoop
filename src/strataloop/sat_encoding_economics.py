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
STRONG_MODES=("native","native_m22","native_g4","exact","known","discovered")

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
            "discovery":discovery,"elapsed_ns":perf_counter_ns()-start}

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
    for mode in ("native","native_m22","native_g4","exact","known"):
        complete=coverage[mode]["complete"] and coverage["discovered"]["complete"]
        pairs[mode]={"comparable":complete,
                     "cold_saving_ns":costs[mode]-costs["discovered"] if complete else None}
    return {"coverage":coverage,"whole_batch_pairs":pairs,
            "unresolved_rows":[{"seed":r["seed"],"regime":r["regime"],
                               "statuses":{m:r["arms"][m]["status"] for m in STRONG_MODES}}
                               for r in rows if any(r["arms"][m]["status"]!="SAT_VERIFIED" for m in STRONG_MODES)],
            "all_arms_complete":all(v["complete"] for v in coverage.values()),
            "selection_authorized":False}


def experiment(raw,expected_sha256,repeats=6,miss_raw=None,miss_sha256=None):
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
            if m in ("native_m22","native_g4"):
                name={"native_m22":"m22","native_g4":"g4"}[m]
                arms[m]=measure(task,target,source["witness"],None,"native",
                                solver=lambda f:solve(f,solver_name=name))
            else:
                arms[m]=measure(task,target,source["witness"],mapping if regime=="reencoded" else None,m)
        rows.append({"seed":72101+i,"regime":regime,"target":target,"order":list(order),"arms":arms})
    comparable=all(v["status"]=="SAT_VERIFIED" for row in rows for v in row["arms"].values())
    warm={m:median(r["arms"][m]["elapsed_ns"] for r in rows) for m in modes}
    total={m:sum(r["arms"][m]["elapsed_ns"] for r in rows)+(0 if m.startswith("native") else source_ns) for m in modes}
    return {"schema":"strataloop.sat-encoding-economics.v2","status":"MEASURED",
            "source":source,"source_acquisition_ns":source_ns,"rows":rows,
            "completion_diagnostics":coverage_comparison(rows,source_ns),
            "warm_median_ns":warm,"cold_batch_ns":total,"comparable":comparable,
            "discovered_hits":sum(r["arms"]["discovered"]["reuse"]=="HIT" for r in rows),
            "cold_saving_vs_native_ns":total["native"]-total["discovered"] if comparable else None,
            "cold_saving_vs_exact_ns":total["exact"]-total["discovered"] if comparable else None,
            "cold_saving_vs_best_fixed_native_ns":min(total[m] for m in modes if m.startswith("native"))-total["discovered"] if comparable else None,
            "best_fixed_native":min((m for m in modes if m.startswith("native")),key=lambda m:total[m]) if comparable else None,
            "independent_source_sha256":miss_sha256 if miss is not None else None,
            "miss_targets":sum(r["regime"]=="independent_source" for r in rows),
            "scope":"derived permutations of pinned source and optional independent CNF; no family generalization",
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
