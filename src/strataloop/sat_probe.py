"""Small deterministic SAT witness-reuse probe, not a competitive SAT solver.

Costs are literal inspections, including rejected cache lookups and final
certificate verification. All tasks have planted witnesses; no UNSAT claims.
"""
import argparse
import hashlib
import json
import random
from itertools import product


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def generate(seed=17, families=8, turns=12, n=8):
    if not (1 <= n <= 12 and 1 <= families <= 100 and 1 <= turns <= 100):
        raise ValueError("probe size out of range")
    rng = random.Random(seed)
    tasks = []
    for family in range(families):
        witness = tuple(rng.randrange(2) for _ in range(n))
        base = [[i+1 if witness[i] else -(i+1)] for i in range(n)]
        rng.shuffle(base)
        for turn in range(turns):
            # Every family has a fixed unique witness; this intentionally
            # favors reuse and is a positive control, not a general benchmark.
            clauses = [list(c) for c in base]
            for _ in range(3):
                i = rng.randrange(n)
                clauses.append([i+1 if witness[i] else -(i+1)])
            tasks.append({"id": f"{family}:{turn}", "family": family,
                          "n": n, "clauses": clauses})
    return tasks


def check(task, witness):
    """Return correctness and number of literal inspections."""
    if len(witness) != task["n"] or any(type(x) is not int or x not in (0, 1) for x in witness):
        return False, 0
    cost = 0
    for clause in task["clauses"]:
        for lit in clause:
            cost += 1
            if bool(witness[abs(lit)-1]) == (lit > 0):
                break
        else:
            return False, cost
    return True, cost


def run(tasks, reuse):
    cache = {}
    rows = []
    for task in tasks:
        work = 0
        answer = None
        hit = False
        if reuse and task["family"] in cache:
            candidate = cache[task["family"]]
            valid, cost = check(task, candidate)
            work += cost
            if valid:
                answer, hit = candidate, True
        if answer is None:
            for candidate in product((0, 1), repeat=task["n"]):
                valid, cost = check(task, candidate)
                work += cost
                if valid:
                    answer = candidate
                    break
        if answer is None:
            raise RuntimeError("positive-control task lacked a witness")
        valid, verification = check(task, answer)
        if not valid:
            raise RuntimeError("invalid certificate")
        if reuse:
            cache[task["family"]] = answer
        rows.append({"id": task["id"], "witness": list(answer),
                     "search_inspections": work, "verification_inspections": verification,
                     "cache_hit": hit})
    return rows


def report(seed=17, families=8, turns=12, n=8):
    tasks = generate(seed, families, turns, n)
    a, b = run(tasks, False), run(tasks, True)
    def total(rows):
        return sum(r["search_inspections"] + r["verification_inspections"] for r in rows)
    return {"schema": "strataloop.sat-positive-control.v0.1",
            "parameters": {"seed": seed, "families": families, "turns": turns, "n": n},
            "cohort_sha256": digest(tasks), "tasks": tasks,
            "fresh": a, "reuse": b,
            "totals": {"fresh": total(a), "reuse": total(b),
                       "cache_hits": sum(r["cache_hit"] for r in b)},
            "scope": "synthetic_unique_witness_positive_control",
            "excluded_costs": ["cache bookkeeping", "generator", "wall time", "memory"],
            "rsi_verified": False}


def verify_report(value):
    """Recompute the entire deterministic workload; do not trust reported totals."""
    if not isinstance(value, dict):
        return False
    try:
        p = value["parameters"]
        if set(p) != {"seed", "families", "turns", "n"} or any(type(v) is not int for v in p.values()):
            return False
        return digest(value) == digest(report(**p))
    except (KeyError, TypeError, ValueError, OverflowError):
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", help="replay a saved report")
    args = parser.parse_args()
    if args.verify:
        from .portable_evidence import load_document
        try:
            ok = verify_report(load_document(args.verify))
        except (OSError, ValueError, TypeError):
            ok = False
        print(json.dumps({"replay_matches": ok, "scope": "reference_replay_only"}))
        return 0 if ok else 1
    print(json.dumps(report(), allow_nan=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
