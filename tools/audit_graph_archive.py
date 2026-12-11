"""Replay archived graph-composition results using the consumer verifier."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import median
from strataloop.graph_replay import replay
from strataloop.sat_probe import digest

def enc(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def audit(raw, expected_sha256):
    if hashlib.sha256(raw).hexdigest()!=expected_sha256:
        raise ValueError("archive JSON digest mismatch")
    report=json.loads(raw)
    if report["schema"]!="strataloop.graph-composition.v0.1":
        raise ValueError("schema mismatch")
    groups=report["groups"]
    modes=("incremental","witness","hybrid","repair")
    total=0
    for key,g in groups.items():
        tasks=g["tasks"]
        if digest(tasks)!=g["cohort_sha256"]:
            raise ValueError("cohort mismatch")
        if len(tasks)!=64 or len(g["trials"])!=8 or set(g["summary"])!=set(modes):
            raise ValueError("unexpected cohort shape")
        task_bytes=enc(tasks)
        policy=enc({"schema":"strataloop.graph-replay.v0.1",
                    "cohort_sha256":hashlib.sha256(task_bytes).hexdigest()})
        for mode in modes:
            times=[]
            for trial in g["trials"]:
                arm=trial[mode]
                rows=[{"id":r["id"],"coloring":r["coloring"]} for r in arm["rows"]]
                result=replay(policy,task_bytes,enc(rows))
                if result["decision"]!="accept" or arm["completed"]!=len(tasks):
                    raise ValueError("certificate or coverage failure")
                t=arm["elapsed_ns"]
                if type(t) is not int or t<0:
                    raise ValueError("invalid reported time")
                times.append(t)
                total+=len(tasks)
            if times!=g["summary"][mode]["raw_ns"] or median(times)!=g["summary"][mode]["median_ns"]:
                raise ValueError("timing summary mismatch")
    if len(groups)!=9 or total!=18432:
        raise ValueError("unexpected archive coverage")
    return {"verified_certificates":total,"groups":len(groups),
            "json_sha256":expected_sha256,
            "scope":"certificate_and_report_statistics_only"}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("report")
    p.add_argument("--sha256",required=True)
    a=p.parse_args()
    print(json.dumps(audit(Path(a.report).read_bytes(),a.sha256),sort_keys=True))
