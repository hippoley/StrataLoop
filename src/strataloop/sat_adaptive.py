"""Online reuse placement on mixed SAT streams; no recursive improvement claim."""
import json
import random
from statistics import median
from time import perf_counter_ns
from importlib.metadata import version

from .sat_incremental import generate_stream, verify_witness
from .sat_probe import digest

MODES = ("native", "always_cache", "same_assumptions", "online")


def mixed_stream(seed, families=8, turns=24):
    rng = random.Random(seed)
    stable = generate_stream(seed=seed, n=60, families=families, turns=turns)
    tasks = []
    for family in range(families):
        flip = False
        for turn in range(turns):
            item = stable[family * turns + turn]
            if rng.random() < (0.1 if (turn // 6 + family) % 2 == 0 else 0.85):
                flip = not flip
            tasks.append({**item, "assumptions": [-a if flip else a for a in item["assumptions"]]})
    return tasks


def run(tasks, mode):
    from pysat.solvers import Glucose3
    if mode not in (*MODES, "compatible_assumptions"):
        raise ValueError("unknown mode")
    active = None
    solver = None
    cache = None
    previous = None
    # Online estimator pools observed hit/miss by current assumption equality.
    # Forced exploration is deterministic and charged to elapsed time.
    stats = {True: [0, 0], False: [0, 0]}
    rows = []
    start = perf_counter_ns()
    try:
        for t in tasks:
            if active != t["family"]:
                if solver is not None:
                    solver.delete()
                    solver = None
                solver = Glucose3(bootstrap_with=t["base"], incr=True)
                active, base = t["family"], t["base"]
                cache, previous = None, None
            elif base != t["base"]:
                raise ValueError("base changed")
            attempt = False
            if cache is not None and mode != "native":
                if mode == "always_cache":
                    attempt = True
                else:
                    same = previous == t["assumptions"]
                    if mode == "compatible_assumptions":
                        attempt = all(bool(cache[abs(a)-1]) == (a > 0) for a in t["assumptions"])
                    elif mode == "same_assumptions":
                        attempt = same
                    else:
                        wins, trials = stats[same]
                        attempt = trials < 2 or (wins + 1) / (trials + 2) >= 0.5
                        if not attempt:
                            # Count opportunities separately to enable bounded exploration.
                            attempt = len(rows) % 11 == 0
            hit = attempt and verify_witness(t, cache)
            if mode == "online" and attempt:
                stats[same][0] += int(hit)
                stats[same][1] += 1
            if hit:
                witness = cache
            else:
                if not solver.solve(assumptions=t["assumptions"]):
                    raise RuntimeError("expected SAT")
                model = {abs(v): int(v > 0) for v in solver.get_model()}
                witness = [model.get(i, 0) for i in range(1, t["n"] + 1)]
                if not verify_witness(t, witness):
                    raise RuntimeError("invalid witness")
            if mode != "native":
                cache, previous = witness, t["assumptions"]
            rows.append({"id": t["id"], "witness": witness, "attempt": attempt, "hit": hit})
    finally:
        if solver is not None:
            solver.delete()
    return {"elapsed_ns": perf_counter_ns() - start, "rows": rows,
            "attempts": sum(r["attempt"] for r in rows), "hits": sum(r["hit"] for r in rows)}


def experiment():
    groups = {}
    # New seeds relative to the earlier calibration seed 31; not a blind external holdout.
    for seed in (101, 203, 307):
        tasks = mixed_stream(seed)
        trials = []
        for i in range(8):
            order = MODES[i % 4:] + MODES[:i % 4]
            trial = {m: run(tasks, m) for m in order}
            for arm in trial.values():
                if len(arm["rows"]) != len(tasks) or not all(
                    t["id"] == r["id"] and verify_witness(t, r["witness"])
                    for t, r in zip(tasks, arm["rows"])
                ):
                    raise RuntimeError("invalid coverage or witness")
            trials.append(trial)
        groups[str(seed)] = {"cohort": digest(tasks), "tasks": tasks, "trials": trials,
                             "summary": {m: {"median_ns": median(t[m]["elapsed_ns"] for t in trials),
                                             "raw_ns": [t[m]["elapsed_ns"] for t in trials],
                                             "hits": trials[0][m]["hits"],
                                             "attempts": trials[0][m]["attempts"]} for m in MODES}}
    return {"schema": "strataloop.adaptive-sat.v0.1", "python_sat": version("python-sat"),
            "groups": groups, "scope": "synthetic_mixed_assumptions", "rsi_verified": False}


if __name__ == "__main__":
    import sys
    result = experiment()
    print(json.dumps({k: v["summary"] for k, v in result["groups"].items()}, sort_keys=True), file=sys.stderr)
    print(json.dumps(result, sort_keys=True, allow_nan=False))
