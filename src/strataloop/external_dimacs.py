"""Strict external DIMACS CNF ingestion and bounded SAT evidence.

External bytes are caller supplied and SHA-256 pinned. SAT witnesses are
checked against original clauses. UNSAT is solver-reported, not proof-checked.
No network downloads or automatic training/holdout assignment.
"""
import hashlib
import json
import re
from pathlib import Path
from time import perf_counter_ns

MAX_BYTES=8*1024*1024
INTEGER=re.compile(r"-?[0-9]+",re.ASCII)


def integer(token):
    if len(token)>12 or INTEGER.fullmatch(token) is None:
        raise ValueError("invalid DIMACS integer")
    return int(token)


def parse(raw,expected_sha256):
    if type(raw) is not bytes or len(raw)>MAX_BYTES:
        raise ValueError("input size")
    if hashlib.sha256(raw).hexdigest()!=expected_sha256:
        raise ValueError("digest mismatch")
    header=None
    clauses=[]
    current=[]
    for line in raw.decode("ascii").splitlines():
        line=line.strip()
        if not line or line.startswith("c"):
            continue
        if line.startswith("p"):
            fields=line.split()
            if header is not None or len(fields)!=4 or fields[:2]!=["p","cnf"]:
                raise ValueError("header")
            n,m=map(integer,fields[2:])
            if not 1<=n<=100000 or not 0<=m<=1000000:
                raise ValueError("dimensions")
            header=(n,m)
            continue
        if header is None:
            raise ValueError("missing header")
        for token in line.split():
            lit=integer(token)
            if lit==0:
                clauses.append(current)
                current=[]
                if len(clauses)>header[1]:
                    raise ValueError("too many clauses")
            else:
                if abs(lit)>header[0]:
                    raise ValueError("literal range")
                current.append(lit)
    if header is None or current or len(clauses)!=header[1]:
        raise ValueError("incomplete DIMACS")
    return {"n":header[0],"clauses":clauses,"sha256":expected_sha256}


def verify(task,model):
    if not isinstance(model,(list,tuple)):
        return False
    n=task["n"]
    if len(model)!=n or any(type(v) is not int or v not in (0,1) for v in model):
        return False
    return all(any(bool(model[abs(l)-1])==(l>0) for l in c) for c in task["clauses"])


def solve(task,conflicts=20000,solver_name="g3"):
    if solver_name not in ("g3","m22","g4"):
        raise ValueError("solver name")
    if type(conflicts) is not int or not 1<=conflicts<=1000000:
        raise ValueError("conflict budget")
    from pysat.solvers import Solver
    start=perf_counter_ns()
    with Solver(name=solver_name,bootstrap_with=task["clauses"]) as solver:
        solver.conf_budget(conflicts)
        status=solver.solve_limited()
        model=None
        if status is True:
            assignments={abs(l):int(l>0) for l in solver.get_model()}
            model=[assignments.get(i,0) for i in range(1,task["n"]+1)]
            if not verify(task,model):
                raise ValueError("invalid SAT witness")
        stats=solver.accum_stats()
    return {"sha256":task["sha256"],"status":"SAT_VERIFIED" if status is True else
            "UNSAT_UNVERIFIED" if status is False else "UNRESOLVED",
            "witness":model,"conflict_budget":conflicts,"solver_stats":stats,
            "elapsed_ns":perf_counter_ns()-start,"rsi_verified":False}


if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("path",type=Path)
    p.add_argument("--sha256",required=True)
    p.add_argument("--conflicts",type=int,default=20000)
    a=p.parse_args()
    with a.path.open("rb") as f:
        task=parse(f.read(MAX_BYTES+1),a.sha256)
    print(json.dumps(solve(task,a.conflicts),sort_keys=True,allow_nan=False))
