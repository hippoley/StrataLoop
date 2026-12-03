"""Bounded meta-policy research harness.

The policy changes both task execution and the generation of subsequent
candidate policies. The evaluator and promotion rule are not mutable.
This is a finite DSL experiment, not arbitrary code evolution or RSI proof.
"""
from dataclasses import dataclass, asdict, replace
from time import perf_counter_ns
import json
from .meta_selection import SOLVERS, cohort, evaluate
from .sat_probe import digest


@dataclass(frozen=True)
class Policy:
    solver: str = "g3"
    breadth: int = 1
    direction: int = 1

    def __post_init__(self):
        if self.solver not in SOLVERS:
            raise ValueError("solver")
        if type(self.breadth) is not int or self.breadth not in (1, 2):
            raise ValueError("breadth")
        if type(self.direction) is not int or self.direction not in (-1, 1):
            raise ValueError("direction")

    def proposals(self):
        # Both execution and mutation policy can be inherited and modified.
        i = SOLVERS.index(self.solver)
        return tuple(replace(self, solver=SOLVERS[(i+self.direction*k)%len(SOLVERS)])
                     for k in range(1,self.breadth+1)) + (
                         replace(self,breadth=3-self.breadth),
                         replace(self,direction=-self.direction))


def complete(result, tasks):
    # Production evaluator checks every SAT witness independently.
    # Completion is necessary, never sufficient to claim improvement.
    return result["completed"] == len(tasks)


def run_arm(mode, stages, audit, evaluator=evaluate):
    if mode not in ("direct","frozen","task_only","meta"):
        raise ValueError("mode")
    policy = Policy()
    ledger = []
    start = perf_counter_ns()
    for screening, validation, deployment in stages:
        prior = policy
        screened = []
        compared = []
        if mode != "direct":
            # Frozen generator uses initial mutation rules but current solver.
            generator = policy if mode == "meta" else replace(policy,breadth=1,direction=1)
            candidates = generator.proposals()
            if mode != "meta":
                candidates = tuple(p for p in candidates if p.solver != policy.solver)
            # A candidate's task solver is screened once, not once per meta variant.
            # Identical solver does not imply a superior mutation policy.
            base = evaluator(policy.solver, screening)
            for solver in dict.fromkeys(p.solver for p in candidates if p.solver != policy.solver):
                result = evaluator(solver, screening)
                screened.append(result)
            eligible = [r for r in screened if complete(r,screening)]
            if complete(base,screening) and eligible:
                best = min(eligible,key=lambda r:r["elapsed_ns"])
                if best["elapsed_ns"] < base["elapsed_ns"]:
                    challenger = replace(policy,solver=best["solver"])
                    old = evaluator(policy.solver,validation)
                    new = evaluator(challenger.solver,validation)
                    compared = [old,new]
                    if (mode != "frozen" and complete(old,validation)
                            and complete(new,validation)
                            and new["elapsed_ns"] < old["elapsed_ns"]):
                        policy = challenger
            # Meta feedback changes the next generation's generator, not
            # current solver acceptance or evaluator. No deployment feedback.
            if mode == "meta":
                policy = replace(policy,
                                 breadth=1 if policy.solver != prior.solver else 2,
                                 direction=prior.direction if policy.solver != prior.solver else -prior.direction)
        else:
            base = None
        discovery_ns = perf_counter_ns()-start if not ledger else perf_counter_ns()-before
        outcome = evaluator(policy.solver,deployment)
        ledger.append({"prior":asdict(prior),"next":asdict(policy),
                       "screening_baseline":base,"screened":screened,
                       "validation":compared,"deployment":outcome,
                       "discovery_ns":discovery_ns})
        before = perf_counter_ns()
    audit_result = evaluator(policy.solver,audit)
    return {"ledger":ledger,"audit":audit_result,"final_policy":asdict(policy),
            "total_ns":perf_counter_ns()-start,
            "completed":sum(r["deployment"]["completed"] for r in ledger),
            "discovery_ns":sum(r["discovery_ns"] for r in ledger)}


def experiment():
    groups = {}
    modes = ("direct","frozen","task_only","meta")
    for seed in (8513,8527,8537):
        stages = [(cohort(seed*100+3*g,100,2),
                   cohort(seed*100+3*g+1,100,4),
                   cohort(seed*100+3*g+2,100,16)) for g in range(6)]
        audit = cohort(seed*100+99,120,16)
        trials = [{m:run_arm(m,stages,audit) for m in modes[i:]+modes[:i]} for i in range(4)]
        groups[str(seed)] = {"stages":stages,"audit":audit,
                             "cohort_sha256":digest([stages,audit]),"trials":trials}
    return {"schema":"strataloop.meta-harness.v0.1","groups":groups,
            "rsi_verified":False,"scope":"finite policy DSL on planted SAT"}


if __name__ == "__main__":
    print(json.dumps(experiment(),sort_keys=True,allow_nan=False))
