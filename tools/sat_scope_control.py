"""Scope compatibility control: changed assumptions need not invalidate a witness."""
import json
import random
from statistics import median
from strataloop.sat_adaptive import run
from strataloop.sat_incremental import generate_stream, verify_witness
from strataloop.sat_probe import digest

MODES = ("native", "always_cache", "same_assumptions", "compatible_assumptions", "online")


def stream(seed, families=8, turns=24):
    rng = random.Random(seed)
    source = generate_stream(seed=seed, n=60, families=families, turns=turns)
    tasks = []
    for family in range(families):
        # Every base is SAT, and assumptions affect disjoint variables.
        # Vary subset and sign to permit both compatible and incompatible changes.
        anchor = source[family * turns]["assumptions"]
        for turn in range(turns):
            t = source[family * turns + turn]
            assumptions = [a if rng.random() > .12 else -a
                           for a in rng.sample(anchor, rng.randint(2, 6))]
            tasks.append({**t, "assumptions": sorted(assumptions, key=abs)})
    return tasks


def experiment():
    groups = {}
    for seed in (401, 503, 607):
        tasks = stream(seed)
        trials = []
        for i in range(10):
            order = MODES[i % 5:] + MODES[:i % 5]
            trial = {m: run(tasks, m) for m in order}
            for m, arm in trial.items():
                if len(arm["rows"]) != len(tasks) or not all(
                    t["id"] == r["id"] and verify_witness(t, r["witness"])
                    for t, r in zip(tasks, arm["rows"])
                ):
                    raise RuntimeError("invalid coverage or witness")
                if m == "compatible_assumptions" and arm["attempts"] != arm["hits"]:
                    raise RuntimeError("compatibility invariant failed")
            trials.append(trial)
        groups[str(seed)] = {"cohort": digest(tasks), "tasks": tasks, "trials": trials,
                             "summary": {m: {"median_ns": median(t[m]["elapsed_ns"] for t in trials),
                                             "raw_ns": [t[m]["elapsed_ns"] for t in trials],
                                             "hits": trials[0][m]["hits"],
                                             "attempts": trials[0][m]["attempts"]} for m in MODES}}
    return {"schema": "strataloop.sat-scope-control.v0.1", "groups": groups,
            "scope": "synthetic_partial_assumption_changes", "rsi_verified": False}


if __name__ == "__main__":
    import sys
    result = experiment()
    print(json.dumps({k: v["summary"] for k, v in result["groups"].items()}, sort_keys=True), file=sys.stderr)
    print(json.dumps(result, sort_keys=True, allow_nan=False))
