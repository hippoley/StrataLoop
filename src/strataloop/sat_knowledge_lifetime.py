"""Actual subprocess lifecycle comparison, including interpreter and DB setup.

All arms receive identical DIMACS bytes. No successful-row filtering.
Fixed native solver portfolio uses the same backend budget convention.
"""
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from time import perf_counter_ns
from .external_dimacs import parse,verify,MAX_BYTES
from .sat_encoding_economics import reencode

MODES=("native","portfolio","persistent","refined")
WORKER="""import sys,json
from pathlib import Path
from strataloop.external_dimacs import parse,solve
from strataloop.sat_encoding_economics import portfolio
from strataloop.sat_knowledge import SatKnowledge
mode,path,sha,db=sys.argv[1:]
raw=Path(path).read_bytes()
if mode in ("persistent","refined"):
    result=SatKnowledge(db,refine=mode=="refined").solve(raw,sha)
else:
    task=parse(raw,sha)
    result=solve(task) if mode=="native" else portfolio(task,full=True)
print(json.dumps(result,allow_nan=False))
"""

def encode(task):
    return (f"p cnf {task['n']} {len(task['clauses'])}\n"+
            "".join(" ".join(map(str,c))+" 0\n" for c in task["clauses"])).encode("ascii")

def invoke(mode,path,sha,db):
    start=perf_counter_ns()
    try:
        out=subprocess.check_output([sys.executable,"-c",WORKER,mode,str(path),sha,str(db)],timeout=30)
    except subprocess.TimeoutExpired:
        return {"status":"UNRESOLVED","witness":None,"route":"timeout",
                "wall_ns":perf_counter_ns()-start}
    result=json.loads(out)
    result["wall_ns"]=perf_counter_ns()-start
    return result

def summarize(rows):
    if not rows:
        raise ValueError("empty cohort")
    totals={}
    for mode in MODES:
        records=[r["arms"][mode] for r in rows]
        if any(type(r["wall_ns"]) is not int or r["wall_ns"]<=0 or
               r["status"] not in ("SAT_VERIFIED","UNRESOLVED","UNSAT_UNVERIFIED") for r in records):
            raise ValueError("invalid measurement")
        totals[mode]={"wall_ns":sum(r["wall_ns"] for r in records),
                      "verified":sum(r["status"]=="SAT_VERIFIED" for r in records)}
    pairs={}
    for mode in ("native","portfolio"):
        comparable=totals[mode]["verified"]==totals["persistent"]["verified"]==len(rows)
        pairs[mode]={"comparable":comparable,
                     "saving_ns":totals[mode]["wall_ns"]-totals["persistent"]["wall_ns"] if comparable else None}
    comparable=totals["persistent"]["verified"]==totals["refined"]["verified"]==len(rows)
    pairs["refined_vs_persistent"]={"comparable":comparable,
        "saving_ns":totals["persistent"]["wall_ns"]-totals["refined"]["wall_ns"] if comparable else None}
    return {"totals":totals,"pairs":pairs,"rsi_verified":False,"selection_authorized":False}

def experiment(raw,sha,miss_raw,miss_sha,runner=invoke):
    task=parse(raw,sha)
    miss=parse(miss_raw,miss_sha)
    cohort=[("acquisition",raw)]
    for i in range(6):
        target,_=reencode(miss if i in (2,5) else task,73101+i)
        cohort.append(("independent" if i in (2,5) else "reencoded",encode(target)))
    cohort.extend([("exact",raw),("exact",raw)])
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        db=root/"knowledge.db"
        refined_db=root/"refined.db"
        for i,(regime,data) in enumerate(cohort):
            path=root/f"{i}.cnf"
            path.write_bytes(data)
            identity=hashlib.sha256(data).hexdigest()
            target=parse(data,identity)
            order=MODES[i%len(MODES):]+MODES[:i%len(MODES)]
            arms={}
            for mode in order:
                result=runner(mode,path,identity,refined_db if mode=="refined" else db)
                if result["status"]=="SAT_VERIFIED":
                    if not verify(target,result["witness"]):
                        raise ValueError("invalid subprocess certificate")
                elif result["witness"] is not None:
                    raise ValueError("unexpected witness")
                arms[mode]=result
            if any(a["status"]=="SAT_VERIFIED" for a in arms.values()) and any(a["status"]=="UNSAT_UNVERIFIED" for a in arms.values()):
                raise ValueError("solver disagreement")
            rows.append({"index":i,"regime":regime,"sha256":identity,"target":target,
                         "order":order,"arms":arms})
        size=db.stat().st_size if db.exists() else 0
        refined_size=refined_db.stat().st_size if refined_db.exists() else 0
    return {"schema":"strataloop.sat-knowledge-lifetime.v2","rows":rows,
            "summary":summarize(rows),"database_bytes":size,"refined_database_bytes":refined_size,
            "refined_routes":[r["arms"]["refined"].get("route") for r in rows],
            "routes":[r["arms"]["persistent"].get("route") for r in rows],
            "scope":"one fresh process per call; pinned source and derived targets; shared fixture construction excluded",
            "portfolio_requested_conflicts":60000,"native_requested_conflicts":20000,
            "execution_authorized":False,"rsi_verified":False}

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("cnf",type=Path)
    p.add_argument("--sha256",required=True)
    p.add_argument("--miss-cnf",required=True,type=Path)
    p.add_argument("--miss-sha256",required=True)
    a=p.parse_args()
    with a.cnf.open("rb") as f:
        raw=f.read(MAX_BYTES+1)
    with a.miss_cnf.open("rb") as f:
        miss=f.read(MAX_BYTES+1)
    print(json.dumps(experiment(raw,a.sha256,miss,a.miss_sha256),sort_keys=True,allow_nan=False))
