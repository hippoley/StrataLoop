"""Compile a pinned historical structural comparison into research-only evidence.

The archive digest must come from a trusted external source. Valid witnesses
and recomputed statistics do not authenticate wall times. No execution grant,
automatic promotion, or generalization outside the historical cohorts.
"""
import hashlib
import json
import zipfile
from io import BytesIO
from pathlib import Path
from statistics import median
from .sat_probe import digest
from .witness_transfer import Graph

MODES=("native","incremental","bounded","proposal","vf2pp")
GROUPS={f"{r}:{s}" for r in ("connected","independent","related") for s in (9113,9127,9133)}
SOURCES=("structural_comparison","structural_reuse","structural_match",
         "component_composition","component_lifetime","graph_composition",
         "related_graph","witness_transfer","sat_probe")


def source_blobs(root):
    result={}
    for name in SOURCES:
        path=f"src/strataloop/{name}.py"
        data=(Path(root)/path).read_bytes()
        result[path]=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
    return result


def unique(pairs):
    result={}
    for k,v in pairs:
        if k in result:
            raise ValueError("duplicate JSON field")
        result[k]=v
    return result


def require(condition,message):
    if not condition:
        raise ValueError(message)


def compile_archive(raw,expected_sha256,source_revision,blobs):
    require(type(raw) is bytes and len(raw)<=8*1024*1024,"archive size")
    require(hashlib.sha256(raw).hexdigest()==expected_sha256,"archive digest mismatch")
    require(set(blobs)=={f"src/strataloop/{n}.py" for n in SOURCES},"source binding coverage")
    require(all(isinstance(x,str) and len(x)==40 and all(c in "0123456789abcdef" for c in x)
                for x in [source_revision,*blobs.values()]),"invalid git identifier")
    with zipfile.ZipFile(BytesIO(raw)) as z:
        require(z.namelist()==["structural-comparison.json"],"archive members")
        require(z.infolist()[0].file_size<=32*1024*1024,"report size")
        doc=json.loads(z.read(z.infolist()[0]),object_pairs_hook=unique)
    require(doc["schema"]=="strataloop.structural-comparison.v1","schema")
    require(doc["networkx_version"]=="3.4.2" and doc["rsi_verified"] is False,"metadata")
    require(set(doc["groups"])==GROUPS,"cohort coverage")
    comparisons={m:[] for m in MODES if m!="incremental"}
    certificates=0
    cohorts={}
    for key,g in sorted(doc["groups"].items()):
        tasks=g["tasks"]
        require(len(tasks)==32 and digest(tasks)==g["cohort_sha256"],"cohort digest")
        regime,seed=key.split(":")
        graphs=[]
        for i,t in enumerate(tasks):
            require(t["id"]==f"{seed}:{regime}:{i}" and t["n"]==60,"task identity")
            graphs.append(Graph(t["n"],tuple(tuple(e) for e in t["edges"])))
        require(len(g["trials"])==5 and set(g["summary"])==set(MODES),"trial coverage")
        require(all(set(t)==set(MODES) for t in g["trials"]),"mode coverage")
        cohorts[key]=g["cohort_sha256"]
        for mode in MODES:
            runs=[t[mode] for t in g["trials"]]
            costs=[]
            for run in runs:
                cost=run["elapsed_ns"]
                require(type(cost) is int and cost>0,"cost")
                costs.append(cost)
                require(len(run["rows"])==32 and run["completed"]==32,"completion")
                for task,graph,row in zip(tasks,graphs,run["rows"]):
                    require(row["id"]==task["id"] and graph.accepts(row["coloring"]),"invalid certificate")
                    certificates+=1
                if mode=="incremental":
                    require(all(type(r["hit"]) is bool and type(r["solved"]) is bool for r in run["rows"]),"incremental counters")
                    hits=sum(r["hit"] for r in run["rows"])
                    calls=sum(r["solved"] for r in run["rows"])
                else:
                    require(all(type(r["hits"]) is int and type(r["calls"]) is int
                                and r["hits"]>=0 and r["calls"]>=0 for r in run["rows"]),"component counters")
                    hits=sum(r["hits"] for r in run["rows"])
                    calls=sum(r["calls"] for r in run["rows"])
                require(run["hits"]==hits and run["calls"]==calls,"counter mismatch")
            summary=g["summary"][mode]
            require(summary["median_ns"]==median(costs),"median mismatch")
            for field in ("completed","hits","calls"):
                require(summary[field]==[r[field] for r in runs],"summary mismatch")
            if mode!="incremental":
                comparisons[mode].extend({"cohort":key,"trial":i,
                    "baseline_ns":t["incremental"]["elapsed_ns"],"candidate_ns":t[mode]["elapsed_ns"]}
                    for i,t in enumerate(g["trials"]))
    return {"schema":"strataloop.research-evidence.v1","archive_sha256":expected_sha256,
            "source_revision":source_revision,"source_blobs":blobs,
            "environment":{"networkx":"3.4.2","historical_runtime_fingerprint":None},
            "cohorts":cohorts,"verified_certificates":certificates,
            "findings":{m:{"pairs":rows,"verdict":"reject" if all(
                r["candidate_ns"]>=r["baseline_ns"] for r in rows) else "unknown"}
                for m,rows in comparisons.items()},
            "timing_remeasured":False,"execution_authorized":False,"rsi_verified":False}


def research_decision(receipt,root):
    """Local source equality is necessary, never sufficient for live routing.

    Receipt is compiler output from a trusted archive, not arbitrary input.
    Return historical research hints only; no dispatch authorization.
    """
    require(receipt["schema"]=="strataloop.research-evidence.v1","receipt schema")
    if receipt["source_blobs"]!=source_blobs(root):
        return {"status":"stale","avoid_repeating":[],"execution_authorized":False}
    return {"status":"historical_only",
            "avoid_repeating":[m for m in ("bounded","proposal","vf2pp")
                               if receipt["findings"][m]["verdict"]=="reject"],
            "execution_authorized":False}
