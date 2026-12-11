"""Paired source/target clause replay economics on pinned external CNF.

Source is the original formula; target adds a fixed unit restriction.
All arms pay source search, target search and witness verification.
Portable replay additionally pays proof extraction and RUP checks.
No timing comparison is promoted unless both stages are verified SAT.
"""
from time import perf_counter_ns
from statistics import median
from .external_dimacs import parse,verify
from .clause_harvest import candidates,replay
from .scoped_sat import digest,validate_formula

MODES=("witness","fresh","incremental","portable")

def target_formula(task,restriction):
    validate_formula(task["n"],task["clauses"])
    validate_formula(task["n"],[[restriction]])
    clauses=task["clauses"]+[[restriction]]
    identity=digest({"n":task["n"],"clauses":clauses})
    return {"n":task["n"],"clauses":clauses,"sha256":identity,
            "source_sha256":task["sha256"],"identity_kind":"ordered_formula_sha256"}

def arm_order(index):
    offset=index%len(MODES)
    return MODES[offset:]+MODES[:offset]

def replay_witness(task,target,witness):
    """Reuse a source SAT assignment only after checking every target clause."""
    from .external_dimacs import verify
    if not verify(task,witness):
        return {"status":"SOURCE_WITNESS_INVALID","witness":None,"stats":{}}
    if not verify(target,witness):
        return {"status":"WITNESS_REJECTED","witness":None,"stats":{}}
    return {"status":"SAT_VERIFIED","witness":list(witness),
            "stats":{"conflicts":0,"decisions":0,"propagations":0,"restarts":0}}

def witness_or_solve(task,target,witness,solve_target):
    result=replay_witness(task,target,witness)
    if result["status"]=="SAT_VERIFIED":
        return {**result,"reuse_status":"HIT"}
    fallback=solve_target(target)
    return {**checked_stage(target,fallback),"reuse_status":result["status"]}

def checked_stage(formula,receipt):
    """Normalize solver evidence without claiming unverified UNSAT or timing."""
    if not isinstance(receipt,dict) or receipt.get("status") not in (
            "SAT_VERIFIED","UNSAT_UNVERIFIED","UNRESOLVED"):
        raise ValueError("unknown solver status")
    status=receipt["status"]
    witness=receipt.get("witness")
    if status=="SAT_VERIFIED":
        if not verify(formula,witness):
            raise ValueError("invalid fallback certificate")
        witness=list(witness)
    elif witness is not None:
        raise ValueError("unexpected witness for incomplete result")
    stats=receipt.get("solver_stats",receipt.get("stats"))
    keys={"conflicts","decisions","propagations","restarts"}
    if not isinstance(stats,dict) or set(stats)!=keys or any(
            type(v) is not int or v<0 for v in stats.values()):
        raise ValueError("invalid solver statistics")
    return {"status":status,"witness":witness,"stats":dict(stats)}


def run(task,mode,restriction=1,conflicts=20000):
    if mode not in MODES or type(restriction) is not int or not 1<=abs(restriction)<=task["n"]:
        raise ValueError("mode or restriction")
    if type(conflicts) is not int or not 1<=conflicts<=1000000:
        raise ValueError("conflicts")
    base=task["clauses"]
    target=target_formula(task,restriction)
    if mode=="witness":
        from .external_dimacs import solve
        start=perf_counter_ns()
        source=checked_stage(task,solve(task,conflicts))
        result=witness_or_solve(task,target,source["witness"],lambda formula: solve(formula,conflicts))
        return {"source":source,"target":result,"proposals":0,
                "transfer":{"accepted":[],"rows":[],"inspections":0},
                "elapsed_ns":perf_counter_ns()-start}
    from pysat.solvers import Solver
    def stage(solver,formula,assumptions=()):
        before=solver.accum_stats()
        solver.conf_budget(conflicts)
        ok=solver.solve_limited(assumptions=list(assumptions))
        witness=None
        if ok is True:
            a={abs(x):int(x>0) for x in solver.get_model()}
            witness=[a.get(i,0) for i in range(1,task["n"]+1)]
            if not verify(formula,witness):
                raise ValueError("invalid certificate")
        after=solver.accum_stats()
        return {"status":"SAT_VERIFIED" if ok is True else "UNSAT_UNVERIFIED" if ok is False else "UNRESOLVED",
                "witness":witness,"stats":{k:after[k]-before[k] for k in after}}
    start=perf_counter_ns()
    proposals=[]
    transfer={"accepted":[],"rows":[],"inspections":0}
    with Solver(name="g3",bootstrap_with=base,with_proof=(mode=="portable")) as solver:
        source=stage(solver,task)
        if mode=="portable":
            proposals=candidates(solver.get_proof() or [],task["n"])
        if mode=="incremental":
            result=stage(solver,target,[restriction])
    if mode!="incremental":
        if mode=="portable":
            transfer=replay(task["n"],target["clauses"],proposals)
        with Solver(name="g3",bootstrap_with=target["clauses"]+transfer["accepted"]) as solver:
            result=stage(solver,target)
    return {"source":source,"target":result,"proposals":len(proposals),
            "transfer":transfer,"elapsed_ns":perf_counter_ns()-start}

def experiment(raw,sha256,repeats=4):
    if type(repeats) is not int or not 1<=repeats<=9:
        raise ValueError("repeats")
    task=parse(raw,sha256)
    # A separate reference run establishes a common satisfiable target.
    # It is experimental fixture setup, not a free deployment knowledge source.
    from .external_dimacs import solve
    setup=solve(task)
    if setup["status"]!="SAT_VERIFIED":
        return {"schema":"strataloop.clause-replay-economics.v3","sha256":sha256,
                "status":"SETUP_UNRESOLVED","setup":setup,"rows":{},
                "median_ns":{},"comparable":False,"net_saving_ns":None,
                "rsi_verified":False}
    restriction=1 if setup["witness"][0] else -1
    rows={m:[] for m in MODES}
    for i in range(repeats):
        for m in arm_order(i):
            rows[m].append(run(task,m,restriction=restriction))
    comparable=all(r[s]["status"]=="SAT_VERIFIED" for v in rows.values() for r in v for s in ("source","target"))
    costs={m:median(r["elapsed_ns"] for r in v) for m,v in rows.items()}
    return {"schema":"strataloop.clause-replay-economics.v3","sha256":sha256,
            "status":"MEASURED","setup":setup,"restriction":restriction,
            "target_formula_sha256":target_formula(task,restriction)["sha256"],
            "order_balanced":repeats%len(MODES)==0,
            "setup_scope":"shared experimental fixture construction; excluded from arm costs","rows":rows,"median_ns":costs,"comparable":comparable,
            "net_saving_ns":min(costs["fresh"],costs["incremental"])-costs["portable"] if comparable else None,
            "portable_vs_witness_ns":costs["witness"]-costs["portable"] if comparable else None,
            "rsi_verified":False}

if __name__=="__main__":
    import argparse,json
    from pathlib import Path
    from .external_dimacs import MAX_BYTES
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("file",type=Path)
    p.add_argument("--sha256",required=True)
    a=p.parse_args()
    with a.file.open("rb") as f:
        print(json.dumps(experiment(f.read(MAX_BYTES+1),a.sha256),sort_keys=True,allow_nan=False))
