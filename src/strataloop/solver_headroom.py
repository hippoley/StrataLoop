"""Measure retrospective solver selection headroom, not a learned policy.

A per-instance oracle is an optimistic descriptive bound on the measured
median cost matrix. It is not a deployable strategy or a speedup proof.
"""
from math import isfinite
from .external_baseline import SOLVERS

def headroom(reports):
    if not reports:
        raise ValueError("empty corpus")
    seen=set()
    totals={name:0 for name in SOLVERS}
    oracle=0
    excluded=[]
    included=[]
    for report in reports:
        if report["schema"]!="strataloop.external-baseline.v1":
            raise ValueError("report schema")
        key=report["sha256"]
        if key in seen:
            raise ValueError("duplicate input")
        seen.add(key)
        if report["comparable_verified_sat"] is not True:
            excluded.append(key)
            continue
        costs=report["median_ns"]
        if set(costs)!=set(SOLVERS) or any(type(v) not in (float,int) or not isfinite(v) or v<=0 for v in costs.values()):
            raise ValueError("invalid cost matrix")
        for name in SOLVERS:
            totals[name]+=costs[name]
        oracle+=min(costs.values())
        included.append(key)
    if not included:
        return {"included":included,"excluded":excluded,"status":"UNRESOLVED","rsi_verified":False}
    fixed=min(totals.values())
    return {"schema":"strataloop.solver-headroom.v1","included":included,"excluded":excluded,
            "fixed_totals_ns":totals,"best_fixed_ns":fixed,"oracle_ns":oracle,
            "optimistic_headroom_ns":fixed-oracle,
            "optimistic_fraction":(fixed-oracle)/fixed,
            "scope":"retrospective medians of verified SAT subset; no training or deployment cost",
            "status":"DESCRIPTIVE_SUBSET" if excluded else "DESCRIPTIVE","rsi_verified":False}

if __name__=="__main__":
    import argparse,json
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("reports",nargs="+",type=Path)
    a=p.parse_args()
    print(json.dumps(headroom([json.loads(f.read_text()) for f in a.reports]),sort_keys=True,allow_nan=False))
