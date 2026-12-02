"""Optional PySAT comparison: fresh vs native incremental vs witness cache.

All tasks are SAT by construction. Shared 3-CNF and changing assumptions.
Timing includes solver construction, certificate checking and cache handling.
No claims about worst-case complexity, adaptive learning or RSI.
"""
import argparse
import json
import random
from time import perf_counter_ns

from .sat_probe import digest, check


def generate_stream(seed=31, n=30, families=4, turns=16, regime="stable"):
    if regime not in ("stable", "drift", "independent"):
        raise ValueError("unknown regime")
    if not (6 <= n <= 200 and 1 <= families <= 40 and 1 <= turns <= 100):
        raise ValueError("invalid dimensions")
    rng = random.Random(seed)
    stream = []
    for family in range(families):
        witness = [rng.randrange(2) for _ in range(n)]
        # Shared constraints on the first half; the second half changes.
        pool = range(1, n // 2 + 1)
        base = []
        for _ in range(n * 2):
            variables = rng.sample(pool, 3)
            clause = [v * rng.choice((-1, 1)) for v in variables]
            if not any(bool(witness[abs(v)-1]) == (v > 0) for v in clause):
                clause[0] = -clause[0]
            base.append(clause)
        for turn in range(turns):
            if regime == "independent":
                key = f"{family}:{turn}"
                active = [rng.randrange(2) for _ in range(n)]
                clauses = [[i+1 if active[i] else -(i+1)] for i in range(n)]
                assumptions = []
            else:
                key = str(family)
                clauses = base
                assumptions = [i+1 if (witness[i] ^ (turn % 2 if regime == "drift" else 0)) else -(i+1)
                               for i in range(n // 2, n)]
            stream.append({"id": f"{family}:{turn}", "family": key, "n": n,
                           "base": clauses, "assumptions": assumptions})
    return stream


def verify_witness(task, witness):
    return check({"n": task["n"], "clauses": task["base"] + [[a] for a in task["assumptions"]]}, witness)[0]


def run(stream, mode, solver_name="g3"):
    from pysat.solvers import Solver
    if mode not in ("fresh", "incremental", "incremental_cache", "cache_single_check"):
        raise ValueError("unknown mode")
    active = None
    active_base = None
    solver = None
    cache = None
    rows = []
    start = perf_counter_ns()
    try:
        for task in stream:
            if mode == "fresh" or task["family"] != active:
                if solver is not None:
                    solver.delete()
                    solver = None
                solver = Solver(name=solver_name, bootstrap_with=task["base"], incr=(mode != "fresh"))
                active, active_base = task["family"], task["base"]
                cache = None
            elif task["base"] != active_base:
                raise ValueError("base changed within incremental family")
            before = solver.accum_stats()
            hit = mode in ("incremental_cache", "cache_single_check") and cache is not None and verify_witness(task, cache)
            if hit:
                witness = cache
            else:
                if not solver.solve(assumptions=task["assumptions"]):
                    raise RuntimeError("expected SAT instance")
                assignment = {abs(v): int(v > 0) for v in solver.get_model()}
                witness = [assignment.get(i, 0) for i in range(1, task["n"]+1)]
            if not (mode == "cache_single_check" and hit) and not verify_witness(task, witness):
                raise RuntimeError("invalid certificate")
            if mode in ("incremental_cache", "cache_single_check"):
                cache = witness
            after = solver.accum_stats()
            rows.append({"id": task["id"], "witness": witness, "cache_hit": bool(hit),
                         "solver_stats": {k: after[k]-before[k] for k in before}})
    finally:
        if solver is not None:
            solver.delete()
    return {"rows": rows, "elapsed_ns": perf_counter_ns()-start,
            "solver_calls": sum(not r["cache_hit"] for r in rows)}


def experiment(seed=31, repeats=3):
    if not 1 <= repeats <= 20:
        raise ValueError("invalid repeats")
    from importlib.metadata import version
    modes = ("fresh", "incremental", "incremental_cache")
    results = {}
    for regime in ("stable", "drift", "independent"):
        stream = generate_stream(seed=seed, regime=regime)
        trials = []
        for repeat in range(repeats):
            order = modes[repeat % 3:] + modes[:repeat % 3]
            trials.append({mode: run(stream, mode) for mode in order})
        results[regime] = {"cohort_sha256": digest(stream), "tasks": stream, "trials": trials}
    return {"schema": "strataloop.sat-incremental.v0.1", "seed": seed,
            "solver": "g3", "python_sat": version("python-sat"), "results": results,
            "scope": "synthetic_controls", "rsi_verified": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=31)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    print(json.dumps(experiment(args.seed, args.repeats), allow_nan=False, sort_keys=True))


if __name__ == "__main__":
    main()
