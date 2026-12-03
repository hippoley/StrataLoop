"""Budgeted research planning from verified historical evidence.

Planning is advisory. Only the pinned archive consumer is used as the
production entry point; arbitrary receipt files are not trust anchors.
Candidate hypotheses are predefined, not open-ended inventions.
"""
import argparse
import json
from pathlib import Path
from .historical_evidence import consume
from .sat_probe import digest

ACTIONS=("bounded","proposal","vf2pp")
# Each experiment unit is a complete cohort/arm run, not a time estimate.
PROBES=(
    ("external_hardness", "Test whether matching overhead amortizes on harder instances", 12),
    ("scope_transfer", "Measure transfer on an independently sourced problem family", 12),
    ("certificate_cost", "Measure verification and retrieval costs separately", 6),
)


def plan_verified(result,budget):
    if type(budget) is not int or not 0<=budget<=10000:
        raise ValueError("budget must be a nonnegative integer <= 10000")
    decision=result["decision"]
    receipt=result["receipt"]
    if decision["execution_authorized"] is not False or receipt["execution_authorized"] is not False:
        raise ValueError("unexpected execution grant")
    avoided=set(decision["avoid_repeating"]) if decision["status"]=="historical_only" else set()
    if not avoided.issubset(ACTIONS):
        raise ValueError("unknown candidate")
    records=[]
    remaining=budget
    if decision["status"]!="historical_only":
        records.append({"id":"refresh_evidence","state":"required","units":0,
                        "reason":"historical source binding is stale"})
    else:
        for action in ACTIONS:
            records.append({"id":action,"state":"defer" if action in avoided else "unknown",
                            "units":0,"reason":"historical scope only; not a universal rejection"})
        for name,hypothesis,units in PROBES:
            if units<=remaining:
                records.append({"id":name,"state":"proposed","units":units,"hypothesis":hypothesis})
                remaining-=units
            else:
                records.append({"id":name,"state":"budget_excluded","units":0,"hypothesis":hypothesis})
    return {"schema":"strataloop.research-plan.v1",
            "evidence_sha256":digest(receipt),"source_revision":receipt["source_revision"],
            "budget_units":budget,"allocated_units":budget-remaining,"remaining_units":remaining,
            "items":records,"execution_authorized":False,"rsi_verified":False}


def plan_archive(path,root,budget):
    return plan_verified(consume(path,root),budget)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("--root",type=Path,default=Path("."))
    parser.add_argument("--budget",type=int,default=12)
    args=parser.parse_args()
    print(json.dumps(plan_archive(args.archive,args.root,args.budget),sort_keys=True,allow_nan=False))
