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


# A unit is one complete experiment-arm run, not a time estimate.
SAT_REPEAT_UNITS=16
SAT_PROBES=(
    ("sat_witness_miss", "Test an independently verified SAT target that excludes the historical witness", 16),
    ("sat_certificate_cost", "Measure persisted witness retrieval and verification separately", 6),
)

def plan_clause_verified(receipt,budget):
    """Internal planner for output of the pinned clause archive consumer only.

    No generalization to changed formulas, implementations or environments.
    A deferred repeat is historical advisory evidence, not measured savings.
    """
    from .clause_evidence import ARCHIVE_SHA,CNF_SHA,REVISION
    if type(budget) is not int or not 0<=budget<=10000:
        raise ValueError("budget")
    if (receipt.get("schema")!="strataloop.clause-evidence.v1"
            or receipt.get("archive_sha256")!=ARCHIVE_SHA
            or receipt.get("source_sha256")!=CNF_SHA
            or receipt.get("source_revision")!=REVISION
            or receipt.get("target_formula_sha256")!="74a503b282142e4f5dc0baee5e081d9d768802734865631f8175eb01ea6e73c1"
            or receipt.get("verified_certificates")!=33
            or receipt.get("verified_clause_acceptances")!=128
            or any(receipt.get(k) is not False for k in
                   ("execution_authorized","rsi_verified","timing_remeasured"))):
        raise ValueError("unexpected clause evidence")
    hint=receipt.get("research_hint")
    if hint not in ("defer_first32_replay","unknown"):
        raise ValueError("unknown research hint")
    defer=hint=="defer_first32_replay"
    items=[{"id":"repeat_first32_replay","state":"defer" if defer else "unknown",
            "units":0,"reference_units":SAT_REPEAT_UNITS,
            "reason":"same historical formula and compatible target only; changed conditions need new evidence"}]
    remaining=budget
    for name,hypothesis,units in SAT_PROBES:
        fits=units<=remaining
        items.append({"id":name,"state":"proposed" if fits else "budget_excluded",
                      "units":units if fits else 0,"hypothesis":hypothesis})
        if fits:
            remaining-=units
    return {"schema":"strataloop.clause-research-plan.v1",
            "evidence_sha256":digest(receipt),"source_revision":REVISION,
            "budget_units":budget,"allocated_units":budget-remaining,"remaining_units":remaining,
            "historical_repeat_reference_units":SAT_REPEAT_UNITS if defer else 0,
            "items":items,"execution_authorized":False,"rsi_verified":False,
            "research_savings_measured":False}

def plan_clause_archive(path,cnf,budget):
    from .clause_evidence import consume as consume_clause
    with Path(path).open("rb") as z,Path(cnf).open("rb") as f:
        return plan_clause_verified(consume_clause(z.read(8*1024*1024+1),
                                                  f.read(8*1024*1024+1)),budget)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("--root",type=Path,default=Path("."))
    parser.add_argument("--budget",type=int,default=12)
    parser.add_argument("--clause-cnf",type=Path,help="Use pinned SAT archive mode")
    args=parser.parse_args()
    plan=plan_clause_archive(args.archive,args.clause_cnf,args.budget) if args.clause_cnf else plan_archive(args.archive,args.root,args.budget)
    print(json.dumps(plan,sort_keys=True,allow_nan=False))
