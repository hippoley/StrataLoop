"""Harvest bounded DRUP additions as untrusted proposals, then replay RUP.

Deletion records are ignored, never treated as additions. Every accepted
clause is independently RUP-checked in the current target context.
"""
from .constraint_transfer import rup
from .scoped_sat import validate_formula

def candidates(lines,n,max_candidates=32,max_width=8,max_lines=10000):
    if any(type(v) is not int or v<1 for v in (max_candidates,max_width,max_lines)):
        raise ValueError("limits")
    seen=set()
    result=[]
    for i,line in enumerate(lines):
        if i>=max_lines:
            break
        fields=line.split()
        if not fields or fields[0] in ("d","c"):
            continue
        if len(fields)>max_width+1 or fields[-1]!="0":
            continue
        try:
            clause=[int(t) for t in fields[:-1]]
            validate_formula(n,[clause])
        except ValueError:
            continue
        if not clause:
            continue
        key=tuple(sorted(set(clause)))
        if any(-v in key for v in key) or key in seen:
            continue
        seen.add(key)
        result.append(list(key))
        if len(result)>=max_candidates:
            break
    return result

def replay(n,target,proposals,budget=1000000):
    validate_formula(n,target)
    validate_formula(n,proposals)
    if type(budget) is not int or not 1<=budget<=10000000:
        raise ValueError("budget")
    active=list(target)
    known={tuple(sorted(set(c))) for c in active}
    accepted=[]
    rows=[]
    work=0
    for clause in proposals:
        key=tuple(sorted(set(clause)))
        if not key or any(-v in key for v in key) or key in known:
            rows.append({"clause":clause,"status":"SKIPPED","inspections":0})
            continue
        if work>=budget:
            rows.append({"clause":clause,"status":"UNRESOLVED","inspections":0})
            continue
        check=rup(n,active,clause,budget-work)
        work+=check["inspections"]
        rows.append({"clause":clause,**check})
        if check["status"]=="VERIFIED":
            active.append(list(clause))
            accepted.append(list(clause))
            known.add(key)
    return {"accepted":accepted,"rows":rows,"inspections":work,"rsi_verified":False}

def harvest(n,source,conflicts=20000):
    validate_formula(n,source)
    if type(conflicts) is not int or not 1<=conflicts<=1000000:
        raise ValueError("conflict budget")
    from pysat.solvers import Solver
    from time import perf_counter_ns
    start=perf_counter_ns()
    with Solver(name="g3",bootstrap_with=source,with_proof=True) as solver:
        solver.conf_budget(conflicts)
        status=solver.solve_limited()
        proof=solver.get_proof() or []
        proposals=candidates(proof,n)
    return {"source_status":"SAT" if status is True else "UNSAT_UNVERIFIED" if status is False else "UNRESOLVED",
            "proof_lines":len(proof),"proposals":proposals,
            "elapsed_ns":perf_counter_ns()-start,"rsi_verified":False}
