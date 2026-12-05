"""Bounded archive pressure probe, with genuine invariant collisions.

Synthetic fixture loading is measured separately from retrieval. A cache
hit is never assumed from a fingerprint. No lifecycle or RSI claim.
"""
import hashlib
import json
import tempfile
from pathlib import Path
from random import Random
from time import perf_counter_ns
from .sat_knowledge import SatKnowledge,MAX_ENTRIES
from .sat_encoding_match import structural_fingerprint
from .scoped_sat import digest
from .external_dimacs import verify
from .sat_knowledge_lifetime import encode

def fixture():
    # One 12-cycle versus two disjoint 6-cycles: same positive degree
    # distribution and clause shapes, but different connectedness.
    n=12
    cycle=[[i,i+1] for i in range(1,n)]+[[n,1]]
    split=[[i,i+1] for i in range(1,6)]+[[6,1]]+[[i,i+1] for i in range(7,12)]+[[12,7]]
    return {"n":n,"clauses":cycle},{"n":n,"clauses":split}

def rows_for(task,count,collision):
    rng=Random(87101)
    seen=set()
    rows=[]
    target_key=digest(task)
    while len(rows)<count:
        clauses=[c[:] for c in task["clauses"]]
        rng.shuffle(clauses)
        if not collision:
            # Positive unit clauses, same dimensions, different invariant.
            clauses=[[rng.randint(1,task["n"])] for _ in clauses]
        item={"n":task["n"],"clauses":clauses}
        key=digest(item)
        if key==target_key or key in seen:
            continue
        seen.add(key)
        witness=[1]*task["n"]
        if not verify(item,witness):
            raise ValueError("fixture witness")
        rows.append((key,item["n"],len(clauses),json.dumps({**item,"witness":witness}),
                     structural_fingerprint(item["n"],clauses)))
    return rows

def experiment():
    source,target=fixture()
    fp=structural_fingerprint(target["n"],target["clauses"])
    if structural_fingerprint(source["n"],source["clauses"])!=fp:
        raise ValueError("collision fixture")
    raw=encode(target)
    sha=hashlib.sha256(raw).hexdigest()
    reports=[]
    for size in (16,64,128,256):
        for collision in (False,True):
            with tempfile.TemporaryDirectory() as tmp:
                calls=[]
                def native(task,conflicts):
                    calls.append(1)
                    return {"status":"SAT_VERIFIED","witness":[1]*task["n"]}
                start=perf_counter_ns()
                store=SatKnowledge(Path(tmp)/"archive.db",solver=native)
                rows=rows_for(source,size,collision)
                with store.store.transaction() as db:
                    db.executemany("INSERT INTO sat_archive(identity,n,m,payload,fingerprint) VALUES(?,?,?,?,?)",rows)
                setup_ns=perf_counter_ns()-start
                result=store.solve(raw,sha)
                if result["route"]!="native" or len(calls)!=1 or not verify(target,result["witness"]):
                    raise ValueError("unexpected reuse")
                if result["candidates_checked"]!=(8 if collision else 0) or result["candidate_truncated"]!=collision:
                    raise ValueError("candidate budget")
                reports.append({"size":size,"collision":collision,"setup_ns":setup_ns,
                                "lookup_ns":result["lookup_ns"],"elapsed_ns":result["elapsed_ns"],
                                "checked":result["candidates_checked"],"truncated":result["candidate_truncated"],
                                "route":result["route"],"status":result["status"]})
    return {"schema":"strataloop.sat-knowledge-pressure.v1","rows":reports,
            "scope":"synthetic archive fixtures; injected trivial native solver; no economic inference",
            "execution_authorized":False,"rsi_verified":False}

if __name__=="__main__":
    print(json.dumps(experiment(),sort_keys=True,allow_nan=False))
