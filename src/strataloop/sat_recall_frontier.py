"""Candidate-cap recall stress test with exact structural verification.

Archive order is deliberately adversarial. The two modes use identical
eight-candidate matching budgets; refinement may inspect more signatures.
Synthetic retrieval experiment, not solver or production economics.
"""
from .sat_fingerprint_ablation import key,run,run_lazy
from .sat_encoding_economics import reencode
from .scoped_sat import digest

def fixture():
    # Same signed degree multiset and clause shapes, distinct components.
    # Swapping the second endpoints of two edges in distinct components
    # joins them without altering any per-variable degree.
    marks=[[i] for i in range(1,9) for _ in range(i)]
    edges=[[i,i+1] for i in range(1,8)]+[[8,1]]
    split=[[1,2],[2,3],[3,4],[4,1],[5,6],[6,7],[7,8],[8,5]]
    return {"n":8,"clauses":split+marks},{"n":8,"clauses":edges+marks}

def cohort(rank,seed):
    if type(rank) is not int or not 1<=rank<=256:
        raise ValueError("rank")
    noise,target=fixture()
    if key(noise,False)!=key(target,False) or key(noise,True)==key(target,True):
        raise ValueError("invalid collision fixture")
    archive=[]
    seen=set()
    for i in range(rank-1):
        item,_=reencode(noise,seed+i)
        ident=digest({"n":item["n"],"clauses":item["clauses"]})
        if ident in seen:
            raise ValueError("duplicate fixture")
        seen.add(ident)
        archive.append(item)
    item,_=reencode(target,seed+10000)
    archive.append(item)
    queries=[reencode(target,seed+20000+i)[0] for i in range(4)]
    return archive,queries

def experiment():
    rows=[]
    for seed in (89101,89103,89107):
        for rank in (1,9,64,256):
            archive,targets=cohort(rank,seed)
            arms={}
            modes=("base","enhanced","lazy")
            i=(89101,89103,89107).index(seed)
            for mode in modes[i:]+modes[:i]:
                arms[mode]=run_lazy(archive,targets) if mode=="lazy" else run(archive,targets,mode=="enhanced")
            expected={"base":4 if rank<=8 else 0,"enhanced":4,"lazy":4}
            for mode in modes:
                if arms[mode]["hits"]!=expected[mode]:
                    raise ValueError("recall control failed")
            rows.append({"seed":seed,"rank":rank,"queries":4,"arms":arms})
    return {"schema":"strataloop.sat-recall-frontier.v1","rows":rows,
            "hits":{m:sum(r["arms"][m]["hits"] for r in rows) for m in ("base","enhanced","lazy")},
            "scope":"synthetic ordered archive; construction excluded equally; no native fallback measured",
            "deployment_authorized":False,"rsi_verified":False}

if __name__=="__main__":
    import json
    print(json.dumps(experiment(),sort_keys=True,allow_nan=False))
