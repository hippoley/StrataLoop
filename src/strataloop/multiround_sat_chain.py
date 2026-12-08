"""Wire the existing MultiRoundKernel into a real three-stage SAT chain."""
from __future__ import annotations
import hashlib
from typing import Callable
from .environment_chain import EnvironmentArtifact, EnvironmentSpec, MetricDirection, StageExecution, run_chain
from .external_dimacs import parse, verify
from .multiround_kernel import MultiRoundKernel

def _digest_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()

def _task(raw: str) -> dict[str, str]:
    if not isinstance(raw, str) or not raw:
        raise ValueError("DIMACS task must be a non-empty ASCII string")
    try:
        encoded = raw.encode("ascii")
    except UnicodeEncodeError as exc:
        raise ValueError("DIMACS task must be ASCII") from exc
    return {"raw_dimacs": raw, "sha256": hashlib.sha256(encoded).hexdigest()}

def run_multiround_sat_chain(*, chain_id: str, task_a: str, task_b: str,
                             budget_per_task: int = 4, conflicts: int = 20000,
                             solver: Callable | None = None) -> dict[str, object]:
    """Discovery -> state hand-off -> target execution -> independent audit."""
    if not chain_id:
        raise ValueError("chain_id is required")
    first, second = _task(task_a), _task(task_b)
    if first["sha256"] == second["sha256"]:
        raise ValueError("task A and task B must have different source digests")
    if type(budget_per_task) is not int or not 0 <= budget_per_task <= 64:
        raise ValueError("budget_per_task must be an integer in [0, 64]")
    if type(conflicts) is not int or not 1 <= conflicts <= 1_000_000:
        raise ValueError("conflicts must be an integer in [1, 1000000]")

    kernel = MultiRoundKernel(solver=solver) if solver is not None else MultiRoundKernel()
    grader_sha = _digest_text("strataloop.external_dimacs.verify.v1")
    stages = (
        EnvironmentSpec("sat-discovery","sat","sat-task","v1","sat-kernel-state","v1",
            "verified_task_completion",0.0,1.0,MetricDirection.HIGHER_IS_BETTER,
            _digest_text(first["sha256"]),"external-dimacs-parser-v1",grader_sha,
            "multiround-kernel-v1",10**15),
        EnvironmentSpec("sat-state-transfer","sat","sat-kernel-state","v1","sat-candidate","v1",
            "verified_target_completion",0.0,1.0,MetricDirection.HIGHER_IS_BETTER,
            _digest_text(second["sha256"]),"external-dimacs-parser-v1",grader_sha,
            "multiround-kernel-v1",10**15),
        EnvironmentSpec("sat-independent-audit","sat-audit","sat-candidate","v1","sat-audit-receipt","v1",
            "independent_witness_validity",0.0,1.0,MetricDirection.HIGHER_IS_BETTER,
            _digest_text("audit:"+second["sha256"]),"external-dimacs-parser-v1",grader_sha,
            "independent-audit-v1",10**15),
    )
    initial = EnvironmentArtifact.create(
        artifact_id=f"{chain_id}:task-a", kind="sat-task", schema_version="v1",
        producer_environment="external-input", payload={"task":first,"next_task":second})

    def execute(spec, payload):
        if spec.environment_id == "sat-discovery":
            task=payload["task"]
            result=kernel.run(task["raw_dimacs"].encode("ascii"),task["sha256"],
                              budget=budget_per_task,conflicts=conflicts)
            valid=result["status"]=="SAT_VERIFIED" and result["witness"] is not None
            return StageExecution({"kernel_state":kernel.export_state(),
                "next_task":payload["next_task"],"source_result":result},
                1.0 if valid else 0.0,int(result["elapsed_ns"]),valid,
                None if valid else "task A did not produce a verified SAT witness")

        if spec.environment_id == "sat-state-transfer":
            kernel.import_state(payload["kernel_state"])
            task=payload["next_task"]
            result=kernel.run(task["raw_dimacs"].encode("ascii"),task["sha256"],
                              budget=budget_per_task,conflicts=conflicts)
            valid=result["status"]=="SAT_VERIFIED" and result["witness"] is not None
            memory_hit=any(e.get("phase")=="probe" and e.get("action")=="memory"
                           and e.get("verified") is True for e in result["events"])
            return StageExecution({"task":task,"witness":result["witness"],
                "target_result":result,"memory_hit":memory_hit,
                "kernel_state":kernel.export_state()},
                1.0 if valid else 0.0,int(result["elapsed_ns"]),valid,
                None if valid else "task B did not produce a verified SAT witness")

        if spec.environment_id == "sat-independent-audit":
            task=payload["task"]
            parsed=parse(task["raw_dimacs"].encode("ascii"),task["sha256"])
            valid=payload["witness"] is not None and verify(parsed,payload["witness"])
            output={"task_sha256":task["sha256"],"witness":payload["witness"],
                "independently_verified":valid,"memory_hit":payload["memory_hit"],
                "target_solver_events":payload["target_result"]["events"],
                "target_elapsed_ns":payload["target_result"]["elapsed_ns"],
                "verifier":"external_dimacs.verify","verifier_revision":"v1"}
            return StageExecution(output,1.0 if valid else 0.0,0,valid,
                None if valid else "independent target witness verification failed")
        raise ValueError(f"unknown environment: {spec.environment_id}")

    receipt=run_chain(chain_id,stages,initial,execute)
    return {"schema":"strataloop.multiround-sat-chain.v1","chain":receipt,
        "complete":receipt.complete,"total_cost_ns":receipt.total_cost_ns,
        "stage_receipts":receipt.stages,"rsi_verified":False,
        "scope":"two-task SAT state-transfer integration probe; not a generalization result"}
