"""Ablation of duplicate cache verification, using the original calibration cohorts."""
import json
from statistics import median
from importlib.metadata import version
from strataloop.sat_incremental import generate_stream, run, verify_witness
from strataloop.sat_probe import digest


def experiment():
    modes = ("incremental", "incremental_cache", "cache_single_check")
    groups = {}
    for regime in ("stable", "drift", "independent"):
        tasks = generate_stream(seed=31, regime=regime)
        trials = []
        for repeat in range(9):
            offset = repeat % len(modes)
            order = modes[offset:] + modes[:offset]
            trial = {m: run(tasks, m) for m in order}
            for m, arm in trial.items():
                if len(arm["rows"]) != len(tasks) or not all(
                    t["id"] == r["id"] and verify_witness(t, r["witness"])
                    for t, r in zip(tasks, arm["rows"])
                ):
                    raise RuntimeError("invalid witness or coverage")
            if trial["incremental_cache"]["rows"] != trial["cache_single_check"]["rows"]:
                raise RuntimeError("ablation changed search semantics")
            trials.append(trial)
        summary = {m: {"median_ns": median(t[m]["elapsed_ns"] for t in trials),
                       "raw_ns": [t[m]["elapsed_ns"] for t in trials],
                       "solver_calls": [t[m]["solver_calls"] for t in trials]}
                   for m in modes}
        groups[regime] = {"cohort_sha256": digest(tasks), "tasks": tasks,
                          "trials": trials, "summary": summary}
    return {"schema": "strataloop.sat-cache-ablation.v0.1",
            "python_sat": version("python-sat"), "seed": 31,
            "scope": "implementation_ablation_on_original_calibration_cohorts",
            "rsi_verified": False, "groups": groups}


if __name__ == "__main__":
    import sys
    report = experiment()
    print(json.dumps({k: v["summary"] for k, v in report["groups"].items()}, sort_keys=True), file=sys.stderr)
    print(json.dumps(report, sort_keys=True, allow_nan=False))
