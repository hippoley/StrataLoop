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
        if mode=="discovered":
            discovery=matcher(task["n"],task["clauses"],target["clauses"])
            chosen=discovery["mapping"] if discovery["status"]=="EQUIVALENT_ENCODING" else None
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

def experiment(raw,expected_sha256,repeats=4):
    if type(repeats) is not int or not 1<=repeats<=8:
        raise ValueError("repeats")
    task=parse(raw,expected_sha256)
    start=perf_counter_ns()
    source=solve(task)
    source_ns=perf_counter_ns()-start
    if source["status"]!="SAT_VERIFIED" or not verify(task,source["witness"]):
        return {"schema":"strataloop.sat-encoding-economics.v1","source":source,
                "status":"SOURCE_UNRESOLVED","comparable":False,"rsi_verified":False}
    rows=[]
    for i in range(repeats):
        target,mapping=reencode(task,72101+i)
        order=MODES[i%4:]+MODES[:i%4]
        arms={m:measure(task,target,source["witness"],mapping,m) for m in order}
        rows.append({"seed":72101+i,"target":target,"order":list(order),"arms":arms})
    comparable=all(v["status"]=="SAT_VERIFIED" for row in rows for v in row["arms"].values())
    warm={m:median(r["arms"][m]["elapsed_ns"] for r in rows) for m in MODES}
    total={m:sum(r["arms"][m]["elapsed_ns"] for r in rows)+(0 if m=="native" else source_ns) for m in MODES}
    return {"schema":"strataloop.sat-encoding-economics.v1","status":"MEASURED",
            "source":source,"source_acquisition_ns":source_ns,"rows":rows,
            "warm_median_ns":warm,"cold_batch_ns":total,"comparable":comparable,
            "discovered_hits":sum(r["arms"]["discovered"]["reuse"]=="HIT" for r in rows),
            "cold_saving_vs_native_ns":total["native"]-total["discovered"] if comparable else None,
            "cold_saving_vs_exact_ns":total["exact"]-total["discovered"] if comparable else None,
            "scope":"derived unsigned permutations of one pinned source; not independent problem families",
            "known_mapping_cost_excluded":True,"execution_authorized":False,"rsi_verified":False}

if __name__=="__main__":
    import argparse,json
    from pathlib import Path
    from .external_dimacs import MAX_BYTES
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("cnf",type=Path)
    p.add_argument("--sha256",required=True)
    a=p.parse_args()
    with a.cnf.open("rb") as f:
        print(json.dumps(experiment(f.read(MAX_BYTES+1),a.sha256),sort_keys=True,allow_nan=False))
