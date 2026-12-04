"""Mutate a full report and measure rejection of inconsistent claims."""
from copy import deepcopy
from .lifetime_audit import verify_report

def discriminate(report):
    baseline=verify_report(report)
    mutations=[]
    def add(name,change):
        r=deepcopy(report)
        change(r)
        mutations.append((name,r))
    def group(r):return r["groups"]["12101"]
    def trial(r):return group(r)["trials"][0]
    def gen(r):return trial(r)["generations"][0]
    def arm(r):return gen(r)["arms"]["learned"]
    add("missing_seed",lambda r:r["groups"].pop("12101"))
    add("missing_repeat",lambda r:group(r)["trials"].pop())
    add("missing_generation",lambda r:trial(r)["generations"].pop())
    add("wrong_cohort_digest",lambda r:gen(r).update(cohort_sha256="0"*64))
    add("wrong_rule_digest",lambda r:group(r).update(rule_sha256="0"*64))
    add("wrong_execution_mode",lambda r:arm(r).update(mode="witness" if arm(r)["mode"]=="incremental" else "incremental"))
    add("missing_certificate",lambda r:arm(r)["rows"].pop())
    add("invalid_certificate",lambda r:arm(r)["rows"][0].update(coloring=[]))
    add("invalid_cost",lambda r:arm(r).update(elapsed_ns=0))
    add("unreconciled_cost",lambda r:arm(r).update(elapsed_ns=arm(r)["elapsed_ns"]+1))
    add("false_median",lambda r:group(r).update(median_final_saving_ns=group(r)["median_final_saving_ns"]+1))
    add("unsupported_rsi",lambda r:r.update(rsi_verified=True))
    def cal(r):return group(r)["calibration"][0]
    def ca(r):return cal(r)["trials"][0]["incremental"]
    add("missing_calibration",lambda r:group(r)["calibration"].pop())
    add("calibration_digest",lambda r:cal(r).update(cohort_sha256="0"*64))
    add("calibration_repeat",lambda r:cal(r)["trials"].pop())
    add("calibration_certificate",lambda r:ca(r)["rows"][0].update(coloring=[]))
    add("calibration_cost",lambda r:ca(r).update(wall_ns=0))
    add("calibration_median",lambda r:cal(r).update(baseline_ns=cal(r)["baseline_ns"]+1))
    add("calibration_label",lambda r:cal(r).update(beneficial=not cal(r)["beneficial"]))
    add("underreported_training",lambda r:group(r).update(training_ns=0))
    add("fabricated_fit",lambda r:group(r)["fit"].update(candidate_count=group(r)["fit"]["candidate_count"]+1))

    cases=[]
    for name,r in mutations:
        try:
            verify_report(r)
        except ValueError as exc:
            cases.append({"id":name,"rejected":True,"reason":str(exc)})
        else:
            cases.append({"id":name,"rejected":False})
    return {"schema":"strataloop.lifetime-discrimination.v1",
            "positive_control":baseline,"cases":cases,
            "detected":sum(c["rejected"] for c in cases),"total":len(cases),
            "timing_authenticated":False,"rsi_verified":False}

if __name__=="__main__":
    import argparse,json
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("report",type=Path)
    a=p.parse_args()
    result=discriminate(json.loads(a.report.read_text()))
    print(json.dumps(result,sort_keys=True,allow_nan=False))
    if result["detected"]!=result["total"]:
        raise SystemExit(1)
