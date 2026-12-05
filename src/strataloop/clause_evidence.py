"""Offline audit of the pinned four-arm external SAT experiment.

Historical wall times are not independently authenticated. No solver execution
or promotion authority. The caller supplies the original pinned CNF bytes.
"""
import hashlib
import json
import zipfile
from io import BytesIO
from statistics import median
from .external_dimacs import parse,verify
from .scoped_sat import digest
from .constraint_transfer import rup
from .evidence_compiler import require,unique

ARCHIVE_SHA="e39f7f97e87e59982f6ab7258733ae984c8a126b1b1751cb54c6e63486cff22e"
CNF_SHA="e4bd463678faf1882a5c9565aaae9d38fb3e2db93fe7c4782fb4f276c0e335d8"
REVISION="632b1a03e9a8abef42f09c223ab306a60da4e83d"
MODES=("fresh","incremental","portable","witness")

def audit_report(doc,task):
    require(doc["schema"]=="strataloop.clause-replay-economics.v3","schema")
    require(doc["sha256"]==task["sha256"] and doc["rsi_verified"] is False,"source binding")
    require(doc["status"]=="MEASURED" and doc["order_balanced"] is True,"coverage")
    restriction=doc["restriction"]
    require(type(restriction) is int and abs(restriction)==1,"restriction")
    target={**task,"clauses":task["clauses"]+[[restriction]]}
    require(doc["target_formula_sha256"]==digest({"n":task["n"],"clauses":target["clauses"]}),"target binding")
    require(doc["setup"]["status"]=="SAT_VERIFIED" and verify(target,doc["setup"]["witness"]),"setup witness")
    require(set(doc["rows"])==set(MODES),"arms")
    costs={}
    certificates=1
    accepted=0
    for mode in MODES:
        rows=doc["rows"][mode]
        require(len(rows)==4,"repeats")
        for row in rows:
            require(type(row["elapsed_ns"]) is int and row["elapsed_ns"]>0,"elapsed")
            for stage,formula in (("source",task),("target",target)):
                r=row[stage]
                require(r["status"]=="SAT_VERIFIED" and verify(formula,r["witness"]),"invalid certificate")
                certificates+=1
            transfer=row["transfer"]
            if mode=="portable":
                require(row["proposals"]==len(transfer["rows"])==32,"proposal coverage")
                active=list(target["clauses"])
                verified=[]
                work=0
                for item in transfer["rows"]:
                    require(work<1000000,"budget")
                    clause=item["clause"]
                    check=rup(task["n"],active,clause,1000000-work)
                    require(check["status"]==item["status"]=="VERIFIED" and check["inspections"]==item["inspections"],"RUP mismatch")
                    work+=check["inspections"]
                    active.append(clause)
                    verified.append(clause)
                require(verified==transfer["accepted"] and work==transfer["inspections"],"transfer totals")
                accepted+=len(verified)
            else:
                require(row["proposals"]==0 and transfer=={"accepted":[],"rows":[],"inspections":0},"unexpected transfer")
            if mode=="witness":
                require(row["target"]["reuse_status"]=="HIT" and row["source"]["witness"]==row["target"]["witness"],"witness hit")
        costs[mode]=median(r["elapsed_ns"] for r in rows)
    require(doc["comparable"] is True and doc["median_ns"]==costs,"cost summary")
    saving=min(costs["fresh"],costs["incremental"])-costs["portable"]
    require(doc["net_saving_ns"]==saving and doc["portable_vs_witness_ns"]==costs["witness"]-costs["portable"],"net saving")
    reject=all(p["elapsed_ns"]>=b["elapsed_ns"] for p,b in zip(doc["rows"]["portable"],doc["rows"]["incremental"]))
    return {"schema":"strataloop.clause-evidence.v1","source_revision":REVISION,
            "source_sha256":task["sha256"],"target_formula_sha256":doc["target_formula_sha256"],
            "verified_certificates":certificates,"verified_clause_acceptances":accepted,
            "median_ns":costs,"net_saving_ns":saving,
            "research_hint":"defer_first32_replay" if reject else "unknown",
            "scope":"this source and witness-compatible unit restriction, historical v3 experiment",
            "timing_remeasured":False,"execution_authorized":False,"rsi_verified":False}

def consume(raw,cnf):
    require(type(raw) is bytes and len(raw)<=8*1024*1024,"archive size")
    require(hashlib.sha256(raw).hexdigest()==ARCHIVE_SHA,"archive digest")
    task=parse(cnf,CNF_SHA)
    with zipfile.ZipFile(BytesIO(raw)) as z:
        matches=[i for i in z.infolist() if i.filename=="clause-replay.json"]
        require(len(matches)==1 and matches[0].file_size<=2*1024*1024,"report member")
        doc=json.loads(z.read(matches[0]),object_pairs_hook=unique)
    return {**audit_report(doc,task),"archive_sha256":ARCHIVE_SHA}

if __name__=="__main__":
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("cnf",type=Path)
    a=p.parse_args()
    with a.archive.open("rb") as z,a.cnf.open("rb") as f:
        print(json.dumps(consume(z.read(8*1024*1024+1),f.read(8*1024*1024+1)),sort_keys=True,allow_nan=False))
