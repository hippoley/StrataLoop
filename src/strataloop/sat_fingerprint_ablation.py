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

def run_lazy(archive,targets):
    """Refine only a crowded base bucket, memoizing component signatures.
    Preserve archive order and the same eight expensive-check budget.
    """
    start=perf_counter_ns()
    index={}
    for i,item in enumerate(archive):
        index.setdefault(key(item,False),[]).append((i,item))
    build_ns=perf_counter_ns()-start
    start=perf_counter_ns()
    checked=hits=truncated=refined=0
    signatures={}
    for target in targets:
        candidates=index.get(key(target,False),[])
        if len(candidates)>8:
            refined+=1
            signature=component_sizes(target["n"],target["clauses"])
            filtered=[]
            for i,item in candidates:
                if i not in signatures:
                    signatures[i]=component_sizes(item["n"],item["clauses"])
                if signatures[i]==signature:
                    filtered.append((i,item))
            candidates=filtered
        truncated+=len(candidates)>8
        for _,item in candidates[:8]:
            checked+=1
            evidence=discover_mapping(target["n"],item["clauses"],target["clauses"])
            if evidence["status"]=="EQUIVALENT_ENCODING":
                hits+=1
                break
    query_ns=perf_counter_ns()-start
    return {"build_ns":build_ns,"query_ns":query_ns,"total_ns":build_ns+query_ns,
            "checked":checked,"hits":hits,"truncated_queries":truncated,
            "refined_queries":refined,"archive_signatures_computed":len(signatures)}

def mixed_cohort(seed):
    # Mixed buckets; only the two collision buckets are crowded.
    archive=[]
    targets=[]
    for kind in ("separable","residual","positive"):
        a,b=cohort(seed,kind)
        archive.extend(a[:4] if kind=="positive" else a)
        targets.extend(b)
    Random(seed).shuffle(targets)
    return archive,targets

def experiment():
    rows=[]
    for seed in (88101,88103,88107):
        for kind in ("separable","residual","positive","mixed"):
            archive,targets=mixed_cohort(seed) if kind=="mixed" else cohort(seed,kind)
            arms={}
            modes=("base","enhanced","lazy")
            i=(88101,88103,88107).index(seed)
            for mode in modes[i:]+modes[:i]:
                arms[mode]=run_lazy(archive,targets) if mode=="lazy" else run(archive,targets,mode=="enhanced")
            if len({a["hits"] for a in arms.values()})!=1:
                raise ValueError("retrieval regression")
            if kind=="positive" and arms["base"]["hits"]!=len(targets):
                raise ValueError("positive control")
            if kind=="mixed" and arms["base"]["hits"]!=8:
                raise ValueError("mixed positive control")
            if kind in ("separable","residual") and arms["base"]["hits"]:
                raise ValueError("false equivalence")
            rows.append({"seed":seed,"kind":kind,"arms":arms})
    return {"schema":"strataloop.sat-fingerprint-ablation.v2","rows":rows,
            "mixed_totals_ns":{mode:sum(r["arms"][mode]["total_ns"] for r in rows if r["kind"]=="mixed") for mode in ("base","enhanced","lazy")},
            "all_cost_included_for_index_probe":True,"deployment_authorized":False,
            "rsi_verified":False,"scope":"in-memory synthetic index ablation; no SQLite or solver economics"}

if __name__=="__main__":
    import json
    print(json.dumps(experiment(),sort_keys=True,allow_nan=False))
