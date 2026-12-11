"""Independent arithmetic review of a reported prospective ledger.

Uses the existing bounded JSON decoder. Consumer policy must come from a
trusted separate channel. No authentication, certificate replay or authority.
"""
import argparse
import json
import re
from .bound_evidence import decode,read_bytes

def fields(x,names):
    if type(x) is not dict or set(x)!=set(names.split()):
        raise ValueError("fields")

def integer(x,lo,hi):
    if type(x) is not int or not lo<=x<=hi:
        raise ValueError("integer")
    return x

def digest(x):
    if type(x) is not str or not re.fullmatch("[0-9a-f]{64}",x):
        raise ValueError("digest")
    return x

def check(policy_raw,review_raw):
    result={"scope":"reported_arithmetic_only","timing_authenticated":False,
            "execution_authorized":False,"rsi_verified":False}
    try:
        p=decode(policy_raw)
        r=decode(review_raw)
        fields(p,"schema study_key horizon input_sha256 study_ns candidate_rule incumbent_rule")
        fields(r,"schema study_key candidate_rule incumbent_rule horizon study_ns estimated_net_ns observations status timing_authenticated execution_authorized rsi_verified")
        if p["schema"]!="strataloop.prospective-policy.v1" or r["schema"]!="strataloop.prospective-review.v1":
            raise ValueError("schema")
        digest(p["study_key"])
        h=integer(p["horizon"],1,128)
        cost=integer(p["study_ns"],1,10**15)
        ids=p["input_sha256"]
        if type(ids) is not list or len(ids)!=h or len(set(digest(x) for x in ids))!=h:
            raise ValueError("manifest")
        for k in ("study_key","horizon","study_ns","candidate_rule","incumbent_rule"):
            # Exact JSON representation also separates booleans from numbers.
            if json.dumps(p[k],sort_keys=True)!=json.dumps(r[k],sort_keys=True):
                raise ValueError("policy binding: "+k)
        for k in ("timing_authenticated","execution_authorized","rsi_verified"):
            if r[k] is not False:
                raise ValueError("unsupported claim: "+k)
        rows=r["observations"]
        if type(rows) is not list or not 1<=len(rows)<=h:
            raise ValueError("coverage")
        net=-cost
        failed=False
        for i,x in enumerate(rows):
            fields(x,"input_sha256 baseline_ns candidate_ns complete stable")
            if digest(x["input_sha256"])!=ids[i]:
                raise ValueError("input order or identity")
            a=integer(x["baseline_ns"],1,10**15)
            b=integer(x["candidate_ns"],1,10**15)
            if type(x["complete"]) is not bool or type(x["stable"]) is not bool or failed:
                raise ValueError("termination")
            failed=not(x["complete"] and x["stable"])
            if not failed:
                net+=a-b
        if not failed and len(rows)!=h:
            raise ValueError("incomplete terminal ledger")
        eligible=not failed and len(rows)==h and net>0
        expected="ELIGIBLE_FOR_REVIEW" if eligible else "REJECTED"
        if integer(r["estimated_net_ns"],-10**18,10**18)!=net or r["status"]!=expected:
            raise ValueError("summary mismatch")
        return {**result,"decision":"review_eligible" if eligible else "rejected",
                "recomputed_net_ns":net,"observations":len(rows)}
    except (ValueError,TypeError,KeyError,OverflowError,RecursionError) as exc:
        return {**result,"decision":"invalid","reason":str(exc)}

def check_wire(policy_raw,review_raw):
    """Restricted canonical ASCII safe-integer profile for interoperability.

    Not RFC 8785 or the unrestricted legacy JSON interface.
    """
    def checked(raw):
        if type(raw) is not bytes or len(raw)>1000000 or any(b<32 or b>126 for b in raw):
            raise ValueError("wire bytes")
        value=decode(raw)
        def bounded(x,depth=0):
            if depth>32:
                raise ValueError("wire depth")
            if type(x) is int and abs(x)>2**53-1:
                raise ValueError("wire integer")
            if type(x) is float:
                raise ValueError("wire float")
            if type(x) is str and any(not 32<=ord(c)<=126 for c in x):
                raise ValueError("wire string")
            if type(x) is list:
                for item in x:
                    bounded(item,depth+1)
            if type(x) is dict:
                for key,item in x.items():
                    bounded(key,depth+1)
                    bounded(item,depth+1)
        bounded(value)
        if json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")!=raw:
            raise ValueError("noncanonical wire")
    try:
        checked(policy_raw)
        checked(review_raw)
    except (ValueError,TypeError,OverflowError,RecursionError) as exc:
        return {"decision":"invalid","reason":str(exc),"scope":"reported_arithmetic_only",
                "timing_authenticated":False,"execution_authorized":False,"rsi_verified":False}
    return check(policy_raw,review_raw)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy",required=True)
    parser.add_argument("--review",required=True)
    args=parser.parse_args()
    try:
        r=check(read_bytes(args.policy),read_bytes(args.review))
    except (OSError,ValueError) as exc:
        r={"decision":"invalid","reason":str(exc)}
    print(json.dumps(r,sort_keys=True,allow_nan=False))
    return 0 if r["decision"]=="review_eligible" else 1

if __name__=="__main__":
    raise SystemExit(main())
