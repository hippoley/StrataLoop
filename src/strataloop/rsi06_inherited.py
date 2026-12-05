"""RSI-06 candidate: inherited discovery policy, not proof of RSI.

Use the existing native SAT evaluator. Train only on calibration cohorts.
Compare against frozen exhaustive search, frozen two-candidate search and
direct solving. Charge all search and deployment; retain failed runs.
"""
import json
from statistics import median
from time import perf_counter_ns
from .meta_selection import SOLVERS, cohort, evaluate
from .sat_probe import digest

MODES = ("direct", "exhaustive", "frozen_pair", "inherited")


def run_arm(mode, schedule, evaluator=evaluate):
    if mode not in MODES:
        raise ValueError("invalid mode")
    state = {s: (0, 0, 0) for s in SOLVERS}  # successes, attempts, elapsed
    history = []
    start = perf_counter_ns()
    for generation, (calibration, deployment) in enumerate(schedule):
        before = perf_counter_ns()
        prior = dict(state)
        if mode == "direct":
            candidates = []
        elif mode == "exhaustive":
            candidates = list(SOLVERS)
        elif mode == "frozen_pair":
            candidates = list(SOLVERS[:2])
        else:
            # One exploitation slot, one least-tested exploration slot.
            # Never inspect current deployment or future cohorts.
            def rank(s):
                wins, attempts, elapsed = state[s]
                return (-wins / max(1, attempts),
                        elapsed / max(1, attempts), SOLVERS.index(s))
            best = min(SOLVERS, key=rank)
            other = min((s for s in SOLVERS if s != best),
                        key=lambda s: (state[s][1], SOLVERS.index(s)))
            candidates = [best, other]
        search = [evaluator(s, calibration) for s in candidates]
        eligible = [r for r in search if r["completed"] == len(calibration)]
        winner = min(eligible, key=lambda r: r["elapsed_ns"])["solver"] if eligible else SOLVERS[0]
        if mode == "inherited":
            for r in search:
                s = r["solver"]
                wins, attempts, elapsed = state[s]
                state[s] = (wins + int(r["completed"] == len(calibration)),
                            attempts + 1, elapsed + r["elapsed_ns"])
        discovery_ns = perf_counter_ns() - before
        result = evaluator(winner, deployment)
        history.append({"generation": generation, "prior": prior,
                        "next_state": dict(state), "candidates": candidates,
                        "search": search, "winner": winner,
                        "discovery_ns": discovery_ns, "deployment": result,
                        "generation_ns": perf_counter_ns() - before})
    return {"generations": history, "total_ns": perf_counter_ns() - start,
            "discovery_ns": sum(g["discovery_ns"] for g in history),
            "completed": sum(g["deployment"]["completed"] for g in history)}


def experiment():
    groups = {}
    for seed in (8211, 8221, 8231):
        schedule = [(cohort(seed*100+2*g, 100, 4),
                     cohort(seed*100+2*g+1, 100, 16)) for g in range(6)]
        trials = []
        for i in range(4):
            order = MODES[i:] + MODES[:i]
            trials.append({m: run_arm(m, schedule) for m in order})
        summary = {m: {"median_total_ns": median(t[m]["total_ns"] for t in trials),
                       "median_discovery_ns": median(t[m]["discovery_ns"] for t in trials),
                       "completed": [t[m]["completed"] for t in trials],
                       "raw_total_ns": [t[m]["total_ns"] for t in trials]}
                   for m in MODES}
        groups[str(seed)] = {"schedule": schedule, "cohort_sha256": digest(schedule),
                             "trials": trials, "summary": summary}
    return {"schema": "strataloop.rsi06-inherited-discovery.v0.1",
            "groups": groups, "rsi_verified": False,
            "scope": "six-generation finite portfolio selection on planted SAT"}


if __name__ == "__main__":
    print(json.dumps(experiment(), sort_keys=True, allow_nan=False))
