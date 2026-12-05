"""Cost ablation for a candidate structural invariant, not a deployed policy.

Compare base fingerprint against base plus connected-component sizes.
Each arm pays archive fingerprint construction and target lookup/matching.
Only unsigned variable permutations are in scope. No promotion authority.
"""
from collections import Counter
from random import Random
from time import perf_counter_ns
from .sat_encoding_match import structural_fingerprint,discover_mapping
from .scoped_sat import validate_formula,digest
from .sat_encoding_economics import reencode
from .sat_knowledge_pressure import fixture

def component_sizes(n,clauses):
    validate_formula(n,clauses)
    parent=list(range(n))
    size=[1]*n
    def root(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]]
            i=parent[i]
        return i
    for clause in clauses:
        if not clause:
            continue
        a=root(abs(clause[0])-1)
        for lit in clause[1:]:
            b=root(abs(lit)-1)
            if a==b:
                continue
            if size[a]<size[b]:
                a,b=b,a
            parent[b]=a
            size[a]+=size[b]
    return tuple(sorted(Counter(root(i) for i in range(n)).values()))

def key(task,enhanced):
    base=structural_fingerprint(task["n"],task["clauses"])
    if not enhanced:
        return base
    return digest({"base":base,"components":component_sizes(task["n"],task["clauses"])})

def residual_fixture():
    # K3,3 and triangular prism are connected 3-regular nonisomorphic graphs.
    a=[[i,j] for i in (1,2,3) for j in (4,5,6)]
    b=[[1,2],[2,3],[3,1],[4,5],[5,6],[6,4],[1,4],[2,5],[3,6]]
    return {"n":6,"clauses":a},{"n":6,"clauses":b}

def cohort(seed,kind):
    if kind=="separable":
        source,target=fixture()
    elif kind=="residual":
        source,target=residual_fixture()
    elif kind=="positive":
        source={"n":5,"clauses":[[1],[-2],[1,2],[1,3],[1,4],[2,3,4],[1,2,3,5]]}
        target,_=reencode(source,seed+10000)
    else:
        raise ValueError("cohort")
    archive=[]
    for i in range(16):
        item,_=reencode(source,seed+i)
        archive.append(item)
    targets=[reencode(target,seed+20000+i)[0] for i in range(8)]
    return archive,targets

def run(archive,targets,enhanced):
    start=perf_counter_ns()
    index={}
    for item in archive:
        index.setdefault(key(item,enhanced),[]).append(item)
    build_ns=perf_counter_ns()-start
    start=perf_counter_ns()
    checked=hits=truncated=0
    for target in targets:
        candidates=index.get(key(target,enhanced),[])
        truncated+=len(candidates)>8
        for item in candidates[:8]:
            checked+=1
            evidence=discover_mapping(target["n"],item["clauses"],target["clauses"])
            if evidence["status"]=="EQUIVALENT_ENCODING":
                hits+=1
                break
    query_ns=perf_counter_ns()-start
    return {"build_ns":build_ns,"query_ns":query_ns,"total_ns":build_ns+query_ns,
            "checked":checked,"hits":hits,"truncated_queries":truncated}

def experiment():
    rows=[]
    for seed in (88101,88103,88107):
        for kind in ("separable","residual","positive"):
            archive,targets=cohort(seed,kind)
            arms={}
            for enhanced in ((False,True) if seed%4==1 else (True,False)):
                arms["enhanced" if enhanced else "base"]=run(archive,targets,enhanced)
            if arms["base"]["hits"]!=arms["enhanced"]["hits"]:
                raise ValueError("retrieval regression")
            if kind=="positive" and arms["base"]["hits"]!=len(targets):
                raise ValueError("positive control")
            if kind!="positive" and arms["base"]["hits"]:
                raise ValueError("false equivalence")
            rows.append({"seed":seed,"kind":kind,"arms":arms})
    return {"schema":"strataloop.sat-fingerprint-ablation.v1","rows":rows,
            "all_cost_included_for_index_probe":True,"deployment_authorized":False,
            "rsi_verified":False,"scope":"in-memory synthetic index ablation; no SQLite or solver economics"}

if __name__=="__main__":
    import json
    print(json.dumps(experiment(),sort_keys=True,allow_nan=False))
