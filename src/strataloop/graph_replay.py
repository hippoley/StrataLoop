"""Standalone replay of graph coloring certificates against consumer-owned tasks.

Recomputes correctness and coverage, not elapsed time or proof of execution.
No solver or external dependency required.
"""
import argparse
import hashlib
import json
import re
from .bound_evidence import decode, read_bytes
from .portable_evidence import _fields

def integer(x,low,high):
    return type(x) is int and low<=x<=high

def replay(policy_raw,tasks_raw,results_raw):
    scope="graph_certificate_replay_not_execution_proof"
    try:
        policy=decode(policy_raw)
        _fields(policy,"schema cohort_sha256")
        if policy["schema"]!="strataloop.graph-replay.v0.1":
            raise ValueError("unsupported schema")
        expected=policy["cohort_sha256"]
        if not isinstance(expected,str) or not re.fullmatch("[0-9a-f]{64}",expected):
            raise ValueError("invalid cohort digest")
        tasks=decode(tasks_raw)
        if hashlib.sha256(tasks_raw).hexdigest()!=expected:
            return {"decision":"incomparable","scope":scope,"reasons":["cohort digest mismatch"]}
        results=decode(results_raw)
        if not isinstance(tasks,list) or not tasks or not isinstance(results,list):
            raise ValueError("invalid cohort or results")
        ids=set()
        for task in tasks:
            _fields(task,"id n edges")
            name=task["id"]
            n=task["n"]
            if not isinstance(name,str) or not name or name in ids or not integer(n,1,100000):
                raise ValueError("invalid task identity or size")
            ids.add(name)
            if not isinstance(task["edges"],list):
                raise ValueError("invalid edges")
            for edge in task["edges"]:
                if not isinstance(edge,list) or len(edge)!=2 or not all(integer(x,0,n-1) for x in edge) or edge[0]==edge[1]:
                    raise ValueError("invalid edge")
        by_id={}
        for row in results:
            _fields(row,"id coloring")
            name=row["id"]
            if not isinstance(name,str) or name not in ids or name in by_id:
                raise ValueError("unknown or duplicate result identity")
            by_id[name]=row["coloring"]
        complete=0
        invalid=[]
        missing=[]
        for task in tasks:
            name=task["id"]
            colors=by_id.get(name)
            if colors is None:
                missing.append(name)
            elif not isinstance(colors,list) or len(colors)!=task["n"] or not all(integer(x,0,2) for x in colors) or any(colors[u]==colors[v] for u,v in task["edges"]):
                invalid.append(name)
            else:
                complete+=1
        return {"decision":"accept" if complete==len(tasks) else "reject","scope":scope,
                "cohort_sha256":expected,"results_sha256":hashlib.sha256(results_raw).hexdigest(),
                "metrics":{"completed":complete,"total":len(tasks),"invalid":len(invalid),"missing":len(missing)},
                "invalid_ids":invalid,"missing_ids":missing}
    except (ValueError,TypeError,KeyError,OverflowError,RecursionError) as exc:
        return {"decision":"invalid","scope":scope,"reasons":[str(exc)]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("policy","tasks","results"):
        p.add_argument("--"+k,required=True)
    a=p.parse_args()
    try:
        r=replay(read_bytes(a.policy),read_bytes(a.tasks),read_bytes(a.results))
    except (OSError,ValueError) as exc:
        r={"decision":"invalid","reasons":[str(exc)],"scope":"graph_certificate_replay_not_execution_proof"}
    print(json.dumps(r,sort_keys=True,allow_nan=False))
    return 0 if r["decision"]=="accept" else 1

if __name__=="__main__":
    raise SystemExit(main())
