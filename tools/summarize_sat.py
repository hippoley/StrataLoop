"""Check report coverage and witnesses; summarize measured timings without a speedup assertion."""
import json
import sys
from statistics import median
from strataloop.sat_incremental import generate_stream, verify_witness
from strataloop.sat_probe import digest


def summarize(report):
    assert report["python_sat"] == "1.8.dev30"
    assert report["solver"] == "g3"
    assert set(report["results"]) == {"stable", "drift", "independent"}
    summary = {}
    for regime, group in report["results"].items():
        tasks = generate_stream(seed=report["seed"], regime=regime)
        assert group["tasks"] == tasks and group["cohort_sha256"] == digest(tasks)
        assert len(group["trials"]) == 3
        result = {}
        for mode in ("fresh", "incremental", "incremental_cache"):
            times, calls = [], []
            for trial in group["trials"]:
                assert set(trial) == {"fresh", "incremental", "incremental_cache"}
                arm = trial[mode]
                rows = arm["rows"]
                assert len(rows) == len(tasks)
                assert all(t["id"] == r["id"] and verify_witness(t, r["witness"]) for t, r in zip(tasks, rows))
                expected = 60 if mode == "incremental_cache" and regime == "stable" else 0
                assert sum(r["cache_hit"] for r in rows) == expected
                assert arm["solver_calls"] == len(tasks) - expected
                assert arm["elapsed_ns"] > 0
                times.append(arm["elapsed_ns"])
                calls.append(arm["solver_calls"])
            result[mode] = {"median_ns": median(times), "solver_calls": calls, "raw_ns": times}
        summary[regime] = result
    return summary


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as f:
        print(json.dumps(summarize(json.load(f)), sort_keys=True))
