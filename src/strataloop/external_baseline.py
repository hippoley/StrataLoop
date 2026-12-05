"""Bounded external solver baseline; no training or RSI claim.

Use caller-supplied DIMACS files and trusted SHA256 values. Compare solver
families on identical instances and conflict budgets. No fastest-arm claim
when statuses differ; UNSAT remains unverified.
"""
from time import perf_counter_ns
from statistics import median
from .external_dimacs import parse, verify

SOLVERS=("g3","m22","g4")


def benchmark(raw,sha256,conflicts=20000,repeats=3):
    if type(conflicts) is not int or not 1<=conflicts<=1000000:
        raise ValueError("conflict budget")
    if type(repeats) is not int or not 1<=repeats<=9:
        raise ValueError("repeats")
    from pysat.solvers import Solver
    task=parse(raw,sha256)
    rows={name:[] for name in SOLVERS}
    for i in range(repeats):
        for name in SOLVERS[i%len(SOLVERS):]+SOLVERS[:i%len(SOLVERS)]:
            start=perf_counter_ns()
            with Solver(name=name,bootstrap_with=task["clauses"]) as solver:
                solver.conf_budget(conflicts)
                result=solver.solve_limited()
                witness=None
                if result is True:
                    a={abs(l):int(l>0) for l in solver.get_model()}
                    witness=[a.get(j,0) for j in range(1,task["n"]+1)]
                    if not verify(task,witness):
                        raise ValueError("invalid certificate")
                stats=solver.accum_stats()
            rows[name].append({"status":"SAT_VERIFIED" if result is True else
                "UNSAT_UNVERIFIED" if result is False else "UNRESOLVED",
                "elapsed_ns":perf_counter_ns()-start,"stats":stats,"witness":witness})
    statuses={r["status"] for group in rows.values() for r in group}
    if {"SAT_VERIFIED","UNSAT_UNVERIFIED"}<=statuses:
        raise ValueError("solver status disagreement")
    comparable=statuses=={"SAT_VERIFIED"}
    return {"schema":"strataloop.external-baseline.v1","sha256":sha256,
            "variables":task["n"],"clauses":len(task["clauses"]),
            "conflict_budget":conflicts,"repeats":repeats,"rows":rows,
            "median_ns":{k:median(r["elapsed_ns"] for r in v) for k,v in rows.items()},
            "comparable_verified_sat":comparable,"rsi_verified":False}


if __name__=="__main__":
    import argparse,json
    from pathlib import Path
    from .external_dimacs import MAX_BYTES
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("file",type=Path)
    p.add_argument("--sha256",required=True)
    p.add_argument("--conflicts",type=int,default=20000)
    a=p.parse_args()
    with a.file.open("rb") as f:
        raw=f.read(MAX_BYTES+1)
    print(json.dumps(benchmark(raw,a.sha256,a.conflicts),sort_keys=True,allow_nan=False))
