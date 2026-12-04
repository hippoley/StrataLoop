"""Portable bounded RUP clause checks for a trusted target formula.

A source clause is only a proposal: reverse unit propagation must establish
it against the target, not merely against a related source. No UNSAT claim.
"""
from .scoped_sat import validate_formula

def rup(n,base,clause,budget=100000):
    validate_formula(n,base)
    validate_formula(n,[clause])
    if type(budget) is not int or not 1<=budget<=10000000:
        raise ValueError("budget")
    assigned={}
    work=0
    for lit in clause:
        var=abs(lit)
        value=lit<0
        if var in assigned and assigned[var]!=value:
            return {"status":"VERIFIED","inspections":work}
        assigned[var]=value
    while True:
        changed=False
        for row in base:
            pending=set()
            satisfied=False
            for lit in row:
                if work>=budget:
                    return {"status":"UNRESOLVED","inspections":work}
                work+=1
                var=abs(lit)
                if var not in assigned:
                    pending.add(lit)
                elif assigned[var]==(lit>0):
                    satisfied=True
                    break
            if satisfied:
                continue
            if not pending:
                return {"status":"VERIFIED","inspections":work}
            if len(pending)==1:
                lit=next(iter(pending))
                assigned[abs(lit)]=lit>0
                changed=True
        if not changed:
            return {"status":"NOT_PROVEN","inspections":work}
