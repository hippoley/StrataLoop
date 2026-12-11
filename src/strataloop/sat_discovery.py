"""Executable SAT discovery probe with a separately reserved falsification stage.

The claim concerns literal inspections, not wall-clock speed or general SAT.
All workloads are synthetic, satisfiable, and use the existing witness engine.
"""
from time import perf_counter_ns
from .discovery_lab import discover
from .sat_probe import digest, generate, run, check

HYPOTHESES = {
    "always_beneficial": {"stable": True, "shift": True},
    "conditional_reuse": {"stable": True, "shift": False},
    "never_beneficial": {"stable": False, "shift": False},
    "shift_only": {"stable": False, "shift": True},
}
PROBES = {"stable": 1, "shift": 1}


def workload(seed, shifted):
    tasks = generate(seed=seed, families=4, turns=6, n=6)
    if shifted:
        # Invert the unique satisfying assignment on alternate turns.
        for i, task in enumerate(tasks):
            if i % 2:
                task["clauses"] = [[-lit for lit in c] for c in task["clauses"]]
    return tasks


def measure(tasks):
    results = {}
    for mode in ("fresh", "reuse"):
        start = perf_counter_ns()
        rows = run(tasks, mode == "reuse")
        if len(rows) != len(tasks):
            raise ValueError("incomplete experiment")
        for task, row in zip(tasks, rows):
            if row["id"] != task["id"] or not check(task, row["witness"])[0]:
                raise ValueError("invalid certificate")
        results[mode] = {
            "rows": rows,
            "literal_inspections": sum(r["search_inspections"] + r["verification_inspections"] for r in rows),
            "observed_wall_ns": perf_counter_ns() - start,
        }
    return {"cohort_sha256": digest(tasks), "tasks": tasks, "arms": results,
            "outcome": results["reuse"]["literal_inspections"] < results["fresh"]["literal_inspections"]}


def experiment(budget=4):
    if type(budget) is not int or budget < 0:
        raise ValueError("invalid budget")
    observations = {}
    def oracle(name):
        observations[name] = measure(workload(1701, name == "shift"))
        return observations[name]["outcome"]

    # Reserve two independent workload runs before discovery starts.
    discovery = discover(HYPOTHESES, PROBES, oracle, max(0, budget-2))
    audit = {}
    status = discovery["status"]
    if status == "IDENTIFIED":
        selected = discovery["survivors"][0]
        if budget - discovery["spent"] >= 2:
            for name in PROBES:
                audit[name] = measure(workload(2701, name == "shift"))
            status = ("SUPPORTED_IN_SCOPE" if all(
                audit[name]["outcome"] == HYPOTHESES[selected][name] for name in PROBES
            ) else "FALSIFIED_ON_HOLDOUT")
        else:
            status = "UNRESOLVED"
    return {"schema": "strataloop.sat-discovery.v1",
            "scope": "synthetic unique-witness SAT; literal inspections only",
            "budget_units": budget, "spent_units": discovery["spent"] + len(audit),
            "discovery": discovery, "observations": observations, "audit": audit,
            "status": status, "rsi_verified": False}


if __name__ == "__main__":
    import json
    print(json.dumps(experiment(), sort_keys=True, allow_nan=False))
