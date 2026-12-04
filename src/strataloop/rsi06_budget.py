"""Bounded budget adaptation on held-out planted SAT schedules.

This tests whether prior calibration evidence justifies skipping discovery.
No deployment feedback enters selection. A fixed cadence control separates
savings from doing less work from savings due to adaptive decisions.
"""
import json
from copy import deepcopy
from statistics import median
from time import perf_counter_ns
from .meta_selection import SOLVERS, cohort, evaluate
from .sat_probe import digest, check
from .rsi06_inherited import run_arm

MODES = ("direct", "inherited", "fixed_cadence", "adaptive_budget")


def checked_evaluate(evaluator, solver, tasks, *, clock=perf_counter_ns):
    """Verify SAT evidence against the original cohort before selection."""
    started = clock()
    supplied = deepcopy(tasks)
    result = evaluator(solver, supplied)
    returned = clock()
    if supplied != tasks:
        raise ValueError("evaluator mutated cohort")
    if not isinstance(result, dict) or result.get("solver") != solver:
        raise ValueError("solver identity mismatch")
    completed = result.get("completed")
    elapsed = result.get("elapsed_ns")
    if type(completed) is not int or not 0 <= completed <= len(tasks):
        raise ValueError("invalid completion count")
    if type(elapsed) is not int or elapsed <= 0:
        raise ValueError("invalid elapsed time")
    expected = {task["id"]: task for task in tasks}
    if len(expected) != len(tasks):
        raise ValueError("duplicate cohort task id")
    rows = result.get("rows")
    if not isinstance(rows, list) or len(rows) != len(tasks):
        raise ValueError("missing or extra evidence rows")
    seen = set()
    verified = 0
    for row in rows:
        if not isinstance(row, dict) or type(row.get("id")) is not str:
            raise ValueError("invalid evidence row")
        task_id = row["id"]
        if task_id not in expected or task_id in seen or "witness" not in row:
            raise ValueError("unknown, duplicate or incomplete evidence row")
        seen.add(task_id)
        witness = row["witness"]
        if witness is not None:
            if not isinstance(witness, list) or not check(expected[task_id], witness)[0]:
                raise ValueError("invalid SAT witness")
            verified += 1
    if verified != completed:
        raise ValueError("completion count disagrees with certificates")
    output = deepcopy(result)
    finished = clock()
    if any(type(t) is not int for t in (started, returned, finished)) or not started < returned <= finished:
        raise ValueError("invalid observer clock")
    output["reported_elapsed_ns"] = elapsed
    output["evaluator_wall_ns"] = returned - started
    output["verification_wall_ns"] = finished - returned
    output["elapsed_ns"] = finished - started
    return output


def budget_arm(mode, schedule, evaluator=evaluate, *, clock=perf_counter_ns,
               max_discovery_calls=None, discovery_stop_ns=None):
    if mode not in MODES:
        raise ValueError("invalid mode")
    for limit in (max_discovery_calls, discovery_stop_ns):
        if limit is not None and (type(limit) is not int or limit < 0):
            raise ValueError("invalid discovery limit")
    if mode in ("direct", "inherited") and (max_discovery_calls is not None or discovery_stop_ns is not None):
        raise ValueError("discovery limits require a cadence arm")
    calls = spent = 0
    raw_evaluator = evaluator
    evaluator = lambda solver, tasks: checked_evaluate(raw_evaluator, solver, tasks, clock=clock)
    if mode in ("direct", "inherited"):
        return run_arm(mode, schedule, evaluator)
    # All calibration results are retained; no deployment-based promotion.
    history = []
    streak = 0
    champion = SOLVERS[0]
    last_probe = -1
    start = perf_counter_ns()
    for g, (calibration, deployment) in enumerate(schedule):
        before = perf_counter_ns()
        prior = {"champion": champion, "streak": streak, "last_probe": last_probe}
        due = (g % 3 == 0 if mode == "fixed_cadence"
               else streak < 2 or g - last_probe >= 3)
        candidates = []
        search = []
        stop_reason = None
        if due:
            # Do not begin a portfolio that cannot fit the remaining call quota.
            if max_discovery_calls is not None and calls + len(SOLVERS) > max_discovery_calls:
                stop_reason = "call_quota"
            else:
                for solver in SOLVERS:
                    # Soft time limit: an in-flight synchronous call can overshoot.
                    if discovery_stop_ns is not None and spent >= discovery_stop_ns:
                        stop_reason = "observed_time_limit"
                        break
                    candidates.append(solver)
                    row = evaluator(solver, calibration)
                    search.append(row)
                    calls += 1
                    spent += row["elapsed_ns"]
                if discovery_stop_ns is not None and spent >= discovery_stop_ns:
                    stop_reason = "observed_time_limit"
        if due and stop_reason is None:
            eligible = [r for r in search if r["completed"] == len(calibration)]
            if eligible:
                winner = min(eligible, key=lambda r: r["elapsed_ns"])
                # Require a full-completion runner-up and 10% separation.
                ordered = sorted(eligible, key=lambda r: r["elapsed_ns"])
                decisive = len(ordered) >= 2 and ordered[0]["elapsed_ns"] <= .9 * ordered[1]["elapsed_ns"]
                streak = (streak + 1 if winner["solver"] == champion else 1) if decisive else 0
                champion = winner["solver"]
            else:
                champion = SOLVERS[0]
                streak = 0
            last_probe = g
        discovery_ns = perf_counter_ns() - before
        result = evaluator(champion, deployment)
        history.append({"generation": g, "prior": prior, "candidates": candidates,
                        "search": search, "winner": champion, "deployment": result,
                        "discovery_ns": discovery_ns,
                        "stop_reason": stop_reason,
                        "cumulative_discovery_calls": calls,
                        "cumulative_observed_discovery_ns": spent,
                        "generation_ns": perf_counter_ns() - before,
                        "next_state": {"champion": champion, "streak": streak,
                                       "last_probe": last_probe}})
    return {"generations": history, "total_ns": perf_counter_ns() - start,
            "discovery_limits": {"max_calls": max_discovery_calls, "soft_ns": discovery_stop_ns},
            "discovery_calls": calls, "observed_discovery_ns": spent,
            "discovery_overshoot_ns": max(0, spent - discovery_stop_ns) if discovery_stop_ns is not None else 0,
            "discovery_ns": sum(g["discovery_ns"] for g in history),
            "completed": sum(g["deployment"]["completed"] for g in history)}


def experiment():
    groups = {}
    for seed in (8311, 8321, 8331):
        schedule = [(cohort(seed*100+2*g, 100, 4),
                     cohort(seed*100+2*g+1, 100, 16)) for g in range(9)]
        trials = []
        for i in range(4):
            order = MODES[i:] + MODES[:i]
            trials.append({m: budget_arm(m, schedule) for m in order})
        summary = {m: {"median_total_ns": median(t[m]["total_ns"] for t in trials),
                       "median_discovery_ns": median(t[m]["discovery_ns"] for t in trials),
                       "completed": [t[m]["completed"] for t in trials],
                       "probe_counts": [sum(len(g["candidates"]) for g in t[m]["generations"]) for t in trials],
                       "raw_total_ns": [t[m]["total_ns"] for t in trials]}
                   for m in MODES}
        groups[str(seed)] = {"schedule": schedule, "cohort_sha256": digest(schedule),
                             "trials": trials, "summary": summary}
    return {"schema": "strataloop.rsi06-budget.v0.2", "groups": groups,
            "rsi_verified": False, "scope": "finite portfolio budget adaptation"}


if __name__ == "__main__":
    print(json.dumps(experiment(), sort_keys=True, allow_nan=False))
