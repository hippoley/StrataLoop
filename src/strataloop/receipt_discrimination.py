"""Deterministic response mutation discrimination for external SAT receipts.

Tests receipt verification, not solver correctness or adequacy in general.
A trusted raw input and digest are required; timing is not authenticated.
"""
from copy import deepcopy
from .external_dimacs import parse, verify


def check_receipt(raw,expected_sha256,receipt):
    task=parse(raw,expected_sha256)
    if not isinstance(receipt,dict):
        return False
    if receipt.get("sha256")!=task["sha256"] or receipt.get("rsi_verified") is not False:
        return False
    if receipt.get("status")!="SAT_VERIFIED":
        return False
    return verify(task,receipt.get("witness"))


def discriminate(raw,expected_sha256,receipt,checker=check_receipt):
    if not checker(raw,expected_sha256,receipt):
        raise ValueError("positive control rejected")
    task=parse(raw,expected_sha256)
    mutations={}
    def changed(name,key,value):
        r=deepcopy(receipt)
        r[key]=value
        mutations[name]=r
    changed("digest","sha256","0"*64 if expected_sha256!="0"*64 else "1"*64)
    changed("unsupported_claim","rsi_verified",True)
    changed("unverified_unsat","status","UNSAT_UNVERIFIED")
    changed("missing_witness","witness",None)
    changed("short_witness","witness",list(receipt["witness"])[:-1])
    invalid=list(receipt["witness"])
    invalid[0]=True
    changed("boolean_witness","witness",invalid)
    # Falsify a non-tautological clause. A single bit flip is not
    # necessarily invalid because a CNF may have many satisfying models.
    for clause in task["clauses"]:
        if any(-lit in clause for lit in clause):
            continue
        candidate=list(receipt["witness"])
        for lit in clause:
            candidate[abs(lit)-1]=int(lit<0)
        if not verify(task,candidate):
            changed("falsified_clause","witness",candidate)
            break
    cases=[{"id":name,"rejected":not checker(raw,expected_sha256,r)}
           for name,r in mutations.items()]
    return {"schema":"strataloop.receipt-discrimination.v1",
            "input_sha256":expected_sha256,"positive_control":True,
            "cases":cases,"detected":sum(c["rejected"] for c in cases),
            "total":len(cases),"not_exercised":[] if "falsified_clause" in mutations
            else ["falsified_clause"],"timing_authenticated":False,
            "rsi_verified":False}
