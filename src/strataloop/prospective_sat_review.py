"""Compose the existing arithmetic consumer with raw CNF witness replay.

No solver or producer runtime is invoked. Reported timing and stability
remain unauthenticated; certificates establish satisfiability only.
"""
import argparse
import json
from .bound_evidence import decode,read_bytes
from .prospective_review import check,fields,digest
from .external_dimacs import parse,verify

MAX_TOTAL_INPUT=32*1024*1024

def audit(policy_raw,review_raw,certificate_raw,inputs):
    base={"scope":"sat_witness_replay_and_reported_arithmetic",
          "timing_authenticated":False,"stability_authenticated":False,
          "execution_authorized":False,"rsi_verified":False}
    result=check(policy_raw,review_raw)
    if result["decision"]=="invalid":
        return {**base,"decision":"invalid","reason":result["reason"]}
    try:
        p=decode(policy_raw)
        r=decode(review_raw)
        c=decode(certificate_raw)
        fields(c,"schema study_key pairs")
        if c["schema"]!="strataloop.prospective-sat-certificates.v1" or c["study_key"]!=p["study_key"]:
            raise ValueError("certificate study")
        rows=r["observations"]
        pairs=c["pairs"]
        if type(pairs) is not list or len(pairs)!=len(rows):
            raise ValueError("certificate coverage")
        if type(inputs) is not dict or set(inputs)!=set(p["input_sha256"]):
            raise ValueError("input coverage")
        if any(type(v) is not bytes for v in inputs.values()) or sum(map(len,inputs.values()))>MAX_TOTAL_INPUT:
            raise ValueError("input budget")
        seen=set()
        tasks={}
        for sha in p["input_sha256"]:
            task=parse(inputs[sha],sha)
            # Reject byte variants of the same clause multiset; this is not
            # a general logical-equivalence or variable-renaming checker.
            key=(task["n"],tuple(sorted(tuple(sorted(clause)) for clause in task["clauses"])))
            if key in seen:
                raise ValueError("duplicate formula")
            seen.add(key)
            tasks[sha]=task
        checked=0
        for obs,pair in zip(rows,pairs):
            fields(pair,"input_sha256 baseline_witness candidate_witness")
            sha=digest(pair["input_sha256"])
            if sha!=obs["input_sha256"]:
                raise ValueError("certificate order")
            valid=[]
            for name in ("baseline_witness","candidate_witness"):
                witness=pair[name]
                if witness is None:
                    valid.append(False)
                elif verify(tasks[sha],witness):
                    valid.append(True)
                    checked+=1
                else:
                    raise ValueError("invalid "+name)
            if all(valid)!=obs["complete"]:
                raise ValueError("false completion")
        return {**base,"decision":result["decision"],"recomputed_net_ns":result["recomputed_net_ns"],
                "verified_witnesses":checked,"observations":len(rows)}
    except (ValueError,TypeError,KeyError,OverflowError,RecursionError) as exc:
        return {**base,"decision":"invalid","reason":str(exc)}

def main():
    from pathlib import Path
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("policy","review","certificates","inputs"):
        parser.add_argument("--"+key,required=True)
    args=parser.parse_args()
    try:
        policy=read_bytes(args.policy)
        p=decode(policy)
        ids=p["input_sha256"]
        if type(ids) is not list or not 1<=len(ids)<=128:
            raise ValueError("manifest")
        raw={}
        remaining=MAX_TOTAL_INPUT
        for sha in ids:
            digest(sha)
            if sha in raw:
                raise ValueError("duplicate input")
            with (Path(args.inputs)/(sha+".cnf")).open("rb") as f:
                data=f.read(min(8*1024*1024,remaining)+1)
            if len(data)>min(8*1024*1024,remaining):
                raise ValueError("input budget")
            remaining-=len(data)
            raw[sha]=data
        result=audit(policy,read_bytes(args.review),read_bytes(args.certificates),raw)
    except (OSError,ValueError,TypeError,KeyError,RecursionError) as exc:
        result={"decision":"invalid","reason":str(exc)}
    print(json.dumps(result,sort_keys=True,allow_nan=False))
    return 0 if result["decision"]=="review_eligible" else 1

if __name__=="__main__":
    raise SystemExit(main())
