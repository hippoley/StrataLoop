"""Run a real three-stage SAT hand-off through MultiRoundKernel.

The workload is deliberately a related-task positive control: one source CNF
has a planted unique witness; target CNFs retain that witness while changing
clause order and adding redundant clauses. This tests portable state transfer,
not external generalization or a competitive SAT frontier.
"""
from __future__ import annotations

import argparse
import hashlib
import inspect
import json
import random
from statistics import median
from time import perf_counter_ns
from typing import Callable

from .environment_chain import (
    EnvironmentArtifact,
    EnvironmentSpec,
    MetricDirection,
    StageExecution,
    run_chain,
)
from .external_dimacs import parse
from .multiround_kernel import MultiRoundKernel
from .sat_probe import digest


SOLVER_BUDGET = 4
CONFLICT_BUDGET = 20000
STATE_CAPACITY = 8
STAGE_BUDGET_NS = 10_000_000_000


def _sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _source_digest(value: object) -> str:
    return _sha256(inspect.getsource(value).encode("utf-8"))


def _new_kernel(solver: Callable | None) -> MultiRoundKernel:
    return MultiRoundKernel(capacity=STATE_CAPACITY) if solver is None else MultiRoundKernel(
        solver=solver, capacity=STATE_CAPACITY
    )


def _serialize_cnf(n: int, clauses: list[list[int]]) -> bytes:
    lines = [f"p cnf {n} {len(clauses)}"]
    lines.extend(" ".join(str(literal) for literal in clause) + " 0" for clause in clauses)
    return ("\n".join(lines) + "\n").encode("ascii")


def _task(task_id: str, raw: bytes) -> dict[str, str]:
    return {
        "id": task_id,
        "raw_cnf": raw.decode("ascii"),
        "sha256": _sha256(raw),
    }


def build_task_stream(
    seed: int,
    target_count: int = 4,
    variables: int = 32,
    regime: str = "all_compatible",
) -> dict[str, object]:
    """Build related tasks; evaluator-only labels never enter the environment payload."""
    if type(seed) is not int:
        raise ValueError("seed must be an integer")
    if type(target_count) is not int or not 1 <= target_count <= 16:
        raise ValueError("target_count must be in [1, 16]")
    if type(variables) is not int or not 4 <= variables <= 256:
        raise ValueError("variables must be in [4, 256]")
    if regime not in ("all_compatible", "mixed_transfer", "unrelated_transfer"):
        raise ValueError("unknown transfer regime")
    if regime == "unrelated_transfer" and target_count > (1 << variables) - 3:
        raise ValueError("unrelated_transfer needs enough distinct non-constant assignments")

    rng = random.Random(seed)
    witness = [rng.randrange(2) for _ in range(variables)]
    witness[0], witness[1] = 0, 1
    source_units = [
        [index + 1 if bit else -(index + 1)]
        for index, bit in enumerate(witness)
    ]
    source = _task(f"{seed}:source", _serialize_cnf(variables, source_units))

    targets = []
    evaluation_labels = []
    seen_assignments = {tuple(witness)}
    for target_index in range(target_count):
        target_witness = list(witness)
        label = "source_family"
        if regime == "mixed_transfer" and target_index % 2 == 1:
            # First odd target creates a second satisfiable family. Later odd
            # targets should reuse the witness learned by that fallback.
            target_witness[0] = 1
            target_witness[2] = 0
            label = (
                "new_family_fallback"
                if target_index == 1
                else "learned_family_reuse"
            )
        elif regime == "unrelated_transfer":
            # Every target receives a distinct non-constant assignment. This
            # is a negative-transfer control: no prior witness should fit.
            for _ in range(4096):
                candidate_value = rng.randrange(1, (1 << variables) - 1)
                candidate = [
                    (candidate_value >> index) & 1
                    for index in range(variables)
                ]
                if tuple(candidate) not in seen_assignments:
                    target_witness = candidate
                    break
            else:
                raise ValueError("could not sample a distinct unrelated assignment")
            label = "unrelated_family_fallback"
        seen_assignments.add(tuple(target_witness))

        units = [
            [index + 1 if bit else -(index + 1)]
            for index, bit in enumerate(target_witness)
        ]
        target_rng = random.Random(seed * 1009 + target_index * 9176 + 37)
        clauses = [list(clause) for clause in units]
        for _ in range(variables * 2):
            indexes = target_rng.sample(range(variables), 3)
            clauses.append([
                index + 1 if target_witness[index] else -(index + 1)
                for index in indexes
            ])
        target_rng.shuffle(clauses)
        task = _task(
            f"{seed}:target:{target_index}",
            _serialize_cnf(variables, clauses),
        )
        targets.append(task)
        evaluation_labels.append({
            "id": task["id"],
            "expected_transfer": label,
        })

    return {
        "schema": "strataloop.multiround-task-stream.v1",
        "source": source,
        "targets": targets,
        "evaluation_labels": evaluation_labels,
        "parameters": {
            "seed": seed,
            "target_count": target_count,
            "variables": variables,
            "regime": regime,
            "solver_budget_units_per_task": SOLVER_BUDGET,
            "conflict_budget": CONFLICT_BUDGET,
        },
        "scope": (
            "synthetic related-task positive control; targets share a unique witness"
            if regime == "all_compatible"
            else "synthetic two-family transfer stress test; evaluator labels are not task inputs"
            if regime == "mixed_transfer"
            else "synthetic unrelated-family negative control; each target has a distinct witness"
        ),
    }

def _independent_witness_check(task: dict[str, object], witness: object) -> bool:
    """Separate certificate checker; deliberately does not call external_dimacs.verify."""
    if not isinstance(witness, list):
        return False
    variable_count = task.get("n")
    clauses = task.get("clauses")
    if type(variable_count) is not int or not isinstance(clauses, list):
        return False
    if len(witness) != variable_count:
        return False
    if any(type(value) is not int or value not in (0, 1) for value in witness):
        return False

    for clause in clauses:
        satisfied = False
        for literal in clause:
            variable_value = witness[abs(literal) - 1]
            if (literal > 0 and variable_value == 1) or (literal < 0 and variable_value == 0):
                satisfied = True
                break
        if not satisfied:
            return False
    return True


def _solver_calls(result: dict[str, object]) -> int:
    return sum(event.get("phase") == "execute" for event in result["events"])


def _memory_hits(result: dict[str, object]) -> int:
    return sum(
        event.get("phase") == "probe"
        and event.get("action") == "memory"
        and event.get("verified") is True
        for event in result["events"]
    )


def _result_summary(result: dict[str, object]) -> dict[str, object]:
    return {
        "schema": result["schema"],
        "sha256": result["sha256"],
        "status": result["status"],
        "witness": result["witness"],
        "events": result["events"],
        "budget": result["budget"],
        "remaining": result["remaining"],
        "memory_changed": result["memory_changed"],
        "generation": result["generation"],
        "elapsed_ns": result["elapsed_ns"],
        "solver_calls": _solver_calls(result),
        "memory_hits": _memory_hits(result),
        "execution_authorized": result["execution_authorized"],
        "rsi_verified": result["rsi_verified"],
    }


def run_chain_trial(
    task_stream: dict[str, object],
    solver: Callable | None = None,
    handoff_mode: str = "embedded",
) -> dict[str, object]:
    """Run source discovery -> portable state hand-off -> independent audit.

    embedded carries immutable task bytes in each hand-off. content_addressed
    carries only pinned task references and resolves them from the immutable
    input manifest, avoiding repeated payload duplication.
    """
    if handoff_mode not in ("embedded", "content_addressed"):
        raise ValueError("handoff_mode must be embedded or content_addressed")
    source = task_stream["source"]
    targets = task_stream["targets"]
    if not isinstance(source, dict) or not isinstance(targets, list) or not targets:
        raise ValueError("invalid task stream")
    source_ref = {"id": source["id"], "sha256": source["sha256"]}
    target_refs = [{"id": item["id"], "sha256": item["sha256"]} for item in targets]

    def resolve_manifest(payload: dict[str, object]):
        if payload.get("source_ref") != source_ref or payload.get("target_refs") != target_refs:
            raise ValueError("content-addressed task manifest reference mismatch")
        return source, targets

    source_cohort = digest([source["sha256"]])
    target_cohort = digest([item["sha256"] for item in targets])
    complete_cohort = digest([source["sha256"], [item["sha256"] for item in targets]])
    kernel_revision = _source_digest(MultiRoundKernel.run)
    state_revision = _source_digest(MultiRoundKernel.export_state)
    restore_revision = _source_digest(MultiRoundKernel.import_state)
    audit_revision = _source_digest(_independent_witness_check)

    specs = (
        EnvironmentSpec(
            environment_id="sat-source-discovery",
            domain="sat",
            input_kind="sat-task-stream",
            input_schema_version="v1",
            output_kind="sat-state-handoff",
            output_schema_version="v1",
            metric_name="source_witness_verified",
            baseline=0.0,
            frontier=1.0,
            direction=MetricDirection.HIGHER_IS_BETTER,
            cohort_sha256=source_cohort,
            evaluator_revision="multiround-kernel.v1",
            grader_sha256=_source_digest(_independent_witness_check),
            environment_revision=kernel_revision,
            budget_ns=STAGE_BUDGET_NS,
        ),
        EnvironmentSpec(
            environment_id="sat-target-transfer",
            domain="sat",
            input_kind="sat-state-handoff",
            input_schema_version="v1",
            output_kind="sat-transfer-results",
            output_schema_version="v1",
            metric_name="verified_target_memory_hit_rate",
            baseline=0.0,
            frontier=1.0,
            direction=MetricDirection.HIGHER_IS_BETTER,
            cohort_sha256=target_cohort,
            evaluator_revision="multiround-kernel.v1",
            grader_sha256=_source_digest(_independent_witness_check),
            environment_revision=_sha256((kernel_revision + state_revision + restore_revision).encode()),
            budget_ns=STAGE_BUDGET_NS,
        ),
        EnvironmentSpec(
            environment_id="sat-independent-audit",
            domain="sat",
            input_kind="sat-transfer-results",
            input_schema_version="v1",
            output_kind="sat-audit-receipt",
            output_schema_version="v1",
            metric_name="independent_certificate_coverage",
            baseline=0.0,
            frontier=1.0,
            direction=MetricDirection.HIGHER_IS_BETTER,
            cohort_sha256=complete_cohort,
            evaluator_revision="independent-cnf-audit.v1",
            grader_sha256=audit_revision,
            environment_revision=audit_revision,
            budget_ns=STAGE_BUDGET_NS,
        ),
    )

    details: dict[str, object] = {}
    source_kernel = _new_kernel(solver)
    transfer_kernel = _new_kernel(solver)

    def execute(spec: EnvironmentSpec, payload: dict[str, object]) -> StageExecution:
        if spec.environment_id == "sat-source-discovery":
            stage_started = perf_counter_ns()
            task = payload["source"]
            result = source_kernel.run(
                task["raw_cnf"].encode("ascii"),
                task["sha256"],
                budget=SOLVER_BUDGET,
                conflicts=CONFLICT_BUDGET,
            )
            valid = result["status"] == "SAT_VERIFIED" and isinstance(result["witness"], list)
            details["source_result"] = _result_summary(result)
            if not valid:
                return StageExecution(
                    output_payload=None,
                    metric_value=0.0,
                    cost_ns=result["elapsed_ns"],
                    deliverable_valid=False,
                    failure_reason="source task did not produce a verified SAT witness",
                )
            output = {
                "source_result": _result_summary(result),
                "kernel_state": source_kernel.export_state(),
                "task_stream_schema": payload["schema"],
            }
            if handoff_mode == "embedded":
                output["source"] = task
                output["targets"] = payload["targets"]
            else:
                output["source_ref"] = source_ref
                output["target_refs"] = target_refs
            return StageExecution(output, 1.0, perf_counter_ns() - stage_started)

        if spec.environment_id == "sat-target-transfer":
            stage_started = perf_counter_ns()
            if handoff_mode == "embedded":
                source_task = payload["source"]
                target_tasks = payload["targets"]
            else:
                source_task, target_tasks = resolve_manifest(payload)
            source_result = payload["source_result"]
            source_parsed = parse(source_task["raw_cnf"].encode("ascii"), source_task["sha256"])
            state = payload["kernel_state"]
            source_witness = source_result["witness"]
            # Verify the state payload against the source task before restoring it.
            state_witnesses = state.get("memory") if isinstance(state, dict) else None
            state_valid = (
                source_result.get("status") == "SAT_VERIFIED"
                and isinstance(state_witnesses, list)
                and bool(state_witnesses)
                and all(_independent_witness_check(source_parsed, witness) for witness in state_witnesses)
                and source_witness in state_witnesses
                and state.get("generation") == source_result["generation"]
            )
            if not state_valid:
                return StageExecution(
                    output_payload=None,
                    metric_value=0.0,
                    cost_ns=perf_counter_ns() - stage_started,
                    deliverable_valid=False,
                    failure_reason="portable state does not match independently verified source evidence",
                )
            transfer_kernel.import_state(state)
            rows = []
            for target in target_tasks:
                result = transfer_kernel.run(
                    target["raw_cnf"].encode("ascii"),
                    target["sha256"],
                    budget=SOLVER_BUDGET,
                    conflicts=CONFLICT_BUDGET,
                )
                row = {
                    "id": target["id"],
                    "sha256": target["sha256"],
                    **_result_summary(result),
                }
                rows.append(row)

            hit_count = sum(row["memory_hits"] > 0 for row in rows)
            fallback_count = sum(row["solver_calls"] > 0 for row in rows)
            routes_valid = all(
                (row["memory_hits"] > 0 and row["solver_calls"] == 0)
                or (row["memory_hits"] == 0 and row["solver_calls"] > 0)
                for row in rows
            )
            success = (
                len(rows) == len(target_tasks)
                and all(row["status"] == "SAT_VERIFIED" for row in rows)
                and routes_valid
            )
            output = {
                "source_result": source_result,
                "target_results": rows,
                "kernel_state": transfer_kernel.export_state(),
                "transfer_summary": {
                    "target_count": len(rows),
                    "memory_hits": hit_count,
                    "solver_calls": sum(row["solver_calls"] for row in rows),
                    "fallback_tasks": fallback_count,
                    "generation": transfer_kernel.generation,
                },
            }
            if handoff_mode == "embedded":
                output["source"] = source_task
                output["targets"] = target_tasks
            else:
                output["source_ref"] = source_ref
                output["target_refs"] = target_refs
            details["target_results"] = rows
            return StageExecution(
                output,
                hit_count / len(rows) if rows else 0.0,
                perf_counter_ns() - stage_started,
                deliverable_valid=success,
                failure_reason=None if success else "one or more targets were unresolved or lacked an accounted transfer/fallback route",
            )

        if spec.environment_id == "sat-independent-audit":
            if handoff_mode == "embedded":
                source_task = payload["source"]
                audit_targets = payload["targets"]
            else:
                source_task, audit_targets = resolve_manifest(payload)
            source_result = payload["source_result"]
            target_results = payload["target_results"]
            started = perf_counter_ns()
            source_parsed = parse(source_task["raw_cnf"].encode("ascii"), source_task["sha256"])
            source_valid = (
                source_result.get("status") == "SAT_VERIFIED"
                and _independent_witness_check(source_parsed, source_result["witness"])
            )
            target_checks = []
            for target, result in zip(audit_targets, target_results, strict=True):
                parsed = parse(target["raw_cnf"].encode("ascii"), target["sha256"])
                valid = _independent_witness_check(parsed, result["witness"])
                memory_hit = result["memory_hits"] > 0
                solver_calls = result["solver_calls"]
                route_valid = (
                    (memory_hit and solver_calls == 0)
                    or (not memory_hit and solver_calls > 0)
                )
                target_checks.append({
                    "id": target["id"],
                    "sha256": target["sha256"],
                    "verified": valid,
                    "same_witness_as_source": result["witness"] == source_result["witness"],
                    "memory_hit": memory_hit,
                    "solver_calls": solver_calls,
                    "route": "memory" if memory_hit else "solver_fallback" if solver_calls > 0 else "unaccounted",
                    "route_valid": route_valid,
                })
            all_valid = (
                source_valid
                and len(target_checks) == len(audit_targets)
                and all(item["verified"] for item in target_checks)
                and all(item["route_valid"] for item in target_checks)
            )
            elapsed = perf_counter_ns() - started
            audit = {
                "schema": "strataloop.multiround-independent-audit.v1",
                "source_verified": source_valid,
                "target_checks": target_checks,
                "verified_count": sum(item["verified"] for item in target_checks) + int(source_valid),
                "task_count": len(audit_targets) + 1,
                "all_memory_hits": all(item["memory_hit"] for item in target_checks),
                "fallback_count": sum(item["solver_calls"] > 0 for item in target_checks),
                "all_transfer_routes_accounted": all(item["route_valid"] for item in target_checks),
                "no_target_solver_calls": all(item["solver_calls"] == 0 for item in target_checks),
                "passed": all_valid,
                "grader_sha256": audit_revision,
                "scope": "independent certificate verifier plus transfer/fallback route audit on the pinned synthetic task manifest",
            }
            details["audit"] = audit
            return StageExecution(
                audit,
                audit["verified_count"] / audit["task_count"],
                elapsed,
                deliverable_valid=all_valid,
                failure_reason=None if all_valid else "independent audit rejected a transfer or certificate",
            )

        raise ValueError(f"unknown environment: {spec.environment_id}")

    # Evaluation labels are held outside the environment payload so they
    # cannot leak the expected compatibility route into the transfer policy.
    task_payload = {
        key: value for key, value in task_stream.items()
        if key != "evaluation_labels"
    }
    initial = EnvironmentArtifact.create(
        artifact_id=f"sat-stream:{task_stream['parameters']['seed']}",
        kind="sat-task-stream",
        schema_version="v1",
        producer_environment="multiround-chain-fixture",
        payload=task_payload,
    )
    started = perf_counter_ns()
    def guarded_execute(spec: EnvironmentSpec, payload: dict[str, object]) -> StageExecution:
        started_stage = perf_counter_ns()
        try:
            return execute(spec, payload)
        except (ValueError, TypeError, KeyError, IndexError) as exc:
            return StageExecution(
                output_payload=None,
                metric_value=0.0,
                cost_ns=perf_counter_ns() - started_stage,
                deliverable_valid=False,
                failure_reason=f"{type(exc).__name__}: {exc}",
            )

    receipt = run_chain(
        f"multiround-chain:{task_stream['parameters']['seed']}",
        specs,
        initial,
        guarded_execute,
    )
    wall_ns = perf_counter_ns() - started

    target_results = details.get("target_results", [])
    labels = {item["id"]: item["expected_transfer"] for item in task_stream.get("evaluation_labels", [])}
    expected_transfer = []
    for row in target_results:
        expected = labels.get(row["id"], "unlabelled")
        observed = (
            "memory"
            if row["memory_hits"] > 0
            else "solver_fallback"
            if row["solver_calls"] > 0
            else "unresolved"
        )
        expected_transfer.append({
            "id": row["id"],
            "expected": expected,
            "observed": observed,
            "status": row["status"],
        })
    transfer_diagnostics = {
        "source_family_hits": sum(
            item["expected"] == "source_family" and item["observed"] == "memory"
            for item in expected_transfer
        ),
        "new_family_fallbacks": sum(
            item["expected"] == "new_family_fallback" and item["observed"] == "solver_fallback"
            for item in expected_transfer
        ),
        "learned_family_reuses": sum(
            item["expected"] == "learned_family_reuse" and item["observed"] == "memory"
            for item in expected_transfer
        ),
        "unexpected_source_family_fallbacks": sum(
            item["expected"] == "source_family" and item["observed"] == "solver_fallback"
            for item in expected_transfer
        ),
        "missed_learned_family_reuses": sum(
            item["expected"] == "learned_family_reuse" and item["observed"] != "memory"
            for item in expected_transfer
        ),
        "false_memory_hits_on_new_family": sum(
            item["expected"] == "new_family_fallback" and item["observed"] == "memory"
            for item in expected_transfer
        ),
        "unrelated_family_fallbacks": sum(
            item["expected"] == "unrelated_family_fallback" and item["observed"] == "solver_fallback"
            for item in expected_transfer
        ),
        "false_memory_hits_on_unrelated_family": sum(
            item["expected"] == "unrelated_family_fallback" and item["observed"] == "memory"
            for item in expected_transfer
        ),
    }

    return {
        "complete": receipt.complete,
        "handoff_mode": handoff_mode,
        "total_cost_ns": receipt.total_cost_ns,
        "wall_ns": wall_ns,
        "handoff_payload_bytes": sum(stage.output_payload_bytes for stage in receipt.stages),
        "final_artifact_sha256": receipt.final_artifact_sha256,
        "solver_calls": (
            int(details.get("source_result", {}).get("solver_calls", 0))
            + sum(row["solver_calls"] for row in details.get("target_results", []))
        ),
        "memory_hits": sum(row["memory_hits"] for row in details.get("target_results", [])),
        "audit_passed": bool(details.get("audit", {}).get("passed", False)),
        "source_result": details.get("source_result"),
        "target_results": target_results,
        "expected_transfer": expected_transfer,
        "transfer_diagnostics": transfer_diagnostics,
        "audit": details.get("audit"),
        "stages": [
            {
                "environment_id": stage.environment_id,
                "status": stage.status.value,
                "metric_name": stage.metric_name,
                "metric_value": stage.metric_value,
                "frontier_score": stage.frontier_score,
                "cost_ns": stage.cost_ns,
                "input_artifact_sha256": stage.input_artifact_sha256,
                "output_artifact_sha256": stage.output_artifact_sha256,
                "cohort_sha256": stage.cohort_sha256,
                "evaluator_revision": stage.evaluator_revision,
                "grader_sha256": stage.grader_sha256,
                "reason": stage.reason,
                "output_payload_bytes": stage.output_payload_bytes,
            }
            for stage in receipt.stages
        ],
        "rsi_verified": False,
    }


def _audit_rows(
    tasks: list[dict[str, str]],
    rows: list[dict[str, object]],
) -> tuple[list[dict[str, object]], int]:
    """Apply the same independent CNF certificate audit to every experimental arm."""
    started = perf_counter_ns()
    checks = []
    for task, row in zip(tasks, rows, strict=True):
        parsed = parse(task["raw_cnf"].encode("ascii"), task["sha256"])
        checks.append({
            "id": task["id"],
            "verified": _independent_witness_check(parsed, row["witness"]),
        })
    return checks, perf_counter_ns() - started


def run_direct_control(
    task_stream: dict[str, object],
    solver: Callable | None = None,
) -> dict[str, object]:
    """Solve each task with fresh memory and pay the common independent audit."""
    tasks = [task_stream["source"], *task_stream["targets"]]
    rows = []
    started = perf_counter_ns()
    for task in tasks:
        kernel = _new_kernel(solver)
        result = kernel.run(
            task["raw_cnf"].encode("ascii"),
            task["sha256"],
            budget=SOLVER_BUDGET,
            conflicts=CONFLICT_BUDGET,
        )
        rows.append({
            "id": task["id"],
            "sha256": task["sha256"],
            **_result_summary(result),
        })
    checks, audit_ns = _audit_rows(tasks, rows)
    wall_ns = perf_counter_ns() - started
    return {
        "wall_ns": wall_ns,
        "audit_ns": audit_ns,
        "solver_calls": sum(row["solver_calls"] for row in rows),
        "memory_hits": sum(row["memory_hits"] for row in rows),
        "verified": sum(item["verified"] for item in checks),
        "task_count": len(tasks),
        "audit_passed": all(item["verified"] for item in checks),
        "rows": rows,
        "audit": checks,
        "scope": "fresh kernel per task; same independent certificate audit as other arms",
    }


def run_persistent_control(
    task_stream: dict[str, object],
    solver: Callable | None = None,
) -> dict[str, object]:
    """Use one in-process kernel, then run the common independent certificate audit."""
    tasks = [task_stream["source"], *task_stream["targets"]]
    kernel = _new_kernel(solver)
    rows = []
    started = perf_counter_ns()
    for task in tasks:
        result = kernel.run(
            task["raw_cnf"].encode("ascii"),
            task["sha256"],
            budget=SOLVER_BUDGET,
            conflicts=CONFLICT_BUDGET,
        )
        rows.append({
            "id": task["id"],
            "sha256": task["sha256"],
            **_result_summary(result),
        })

    checks, audit_ns = _audit_rows(tasks, rows)
    wall_ns = perf_counter_ns() - started
    return {
        "wall_ns": wall_ns,
        "audit_ns": audit_ns,
        "solver_calls": sum(row["solver_calls"] for row in rows),
        "memory_hits": sum(row["memory_hits"] for row in rows),
        "verified": sum(item["verified"] for item in checks),
        "task_count": len(tasks),
        "audit_passed": all(item["verified"] for item in checks),
        "rows": rows,
        "audit": checks,
        "scope": "same-process persistent state; no artifact export or restore",
    }


def run_trial(
    seed: int,
    target_count: int = 4,
    variables: int = 32,
    solver: Callable | None = None,
    mode_order: tuple[str, ...] = ("direct", "persistent", "chain", "compact_chain"),
    regime: str = "all_compatible",
) -> dict[str, object]:
    task_stream = build_task_stream(seed, target_count, variables, regime)
    expected_modes = {"direct", "persistent", "chain", "compact_chain"}
    if len(mode_order) != 4 or set(mode_order) != expected_modes:
        raise ValueError("mode_order must contain direct, persistent, chain and compact_chain exactly once")
    results = {}
    for mode in mode_order:
        if mode == "direct":
            results[mode] = run_direct_control(task_stream, solver)
        elif mode == "persistent":
            results[mode] = run_persistent_control(task_stream, solver)
        elif mode == "chain":
            results[mode] = run_chain_trial(task_stream, solver, handoff_mode="embedded")
        else:
            results[mode] = run_chain_trial(task_stream, solver, handoff_mode="content_addressed")

    direct = results["direct"]
    persistent = results["persistent"]
    chain = results["chain"]
    compact_chain = results["compact_chain"]
    return {
        "seed": seed,
        "task_stream": task_stream,
        "direct": direct,
        "persistent": persistent,
        "chain": chain,
        "compact_chain": compact_chain,
        "comparison": {
            "solver_calls": {
                "direct": direct["solver_calls"],
                "persistent": persistent["solver_calls"],
                "portable_chain": chain["solver_calls"],
                "compact_chain": compact_chain["solver_calls"],
            },
            "wall_ns": {
                "direct": direct["wall_ns"],
                "persistent": persistent["wall_ns"],
                "portable_chain": chain["wall_ns"],
                "compact_chain": compact_chain["wall_ns"],
            },
            "memory_hits": {
                "direct": direct["memory_hits"],
                "persistent": persistent["memory_hits"],
                "portable_chain": chain["memory_hits"],
                "compact_chain": compact_chain["memory_hits"],
            },
            "chain_complete": chain["complete"],
            "persistent_audit_passed": persistent["audit_passed"],
            "portable_audit_passed": chain["audit_passed"],
            "compact_chain_complete": compact_chain["complete"],
            "compact_chain_audit_passed": compact_chain["audit_passed"],
        },
    }


def experiment(repeats: int = 3, target_count: int = 4, variables: int = 32) -> dict[str, object]:
    if type(repeats) is not int or not 1 <= repeats <= 9:
        raise ValueError("repeats must be in [1, 9]")
    groups = {}
    for seed in (1201, 1301, 1409):
        for regime in ("all_compatible", "mixed_transfer", "unrelated_transfer"):
            trials = []
            for repeat in range(repeats):
                base_order = ("direct", "persistent", "chain", "compact_chain")
                offset = repeat % len(base_order)
                order = base_order[offset:] + base_order[:offset]
                trials.append(
                    run_trial(
                        seed,
                        target_count,
                        variables,
                        mode_order=order,
                        regime=regime,
                    )
                )

            def values(mode: str, key: str) -> list[int]:
                return [trial[mode][key] for trial in trials]

            direct_wall = values("direct", "wall_ns")
            persistent_wall = values("persistent", "wall_ns")
            chain_wall = values("chain", "wall_ns")
            compact_wall = values("compact_chain", "wall_ns")
            direct_calls = values("direct", "solver_calls")
            persistent_calls = values("persistent", "solver_calls")
            chain_calls = values("chain", "solver_calls")
            compact_calls = values("compact_chain", "solver_calls")
            transfer_keys = (
                "source_family_hits",
                "new_family_fallbacks",
                "learned_family_reuses",
                "unexpected_source_family_fallbacks",
                "missed_learned_family_reuses",
                "false_memory_hits_on_new_family",
                "unrelated_family_fallbacks",
                "false_memory_hits_on_unrelated_family",
            )
            groups[f"{seed}:{regime}"] = {
                "cohort_sha256": digest(trials[0]["task_stream"]),
                "task_stream": trials[0]["task_stream"],
                "trials": trials,
                "summary": {
                    "direct_solver_calls_median": median(direct_calls),
                    "persistent_solver_calls_median": median(persistent_calls),
                    "portable_chain_solver_calls_median": median(chain_calls),
                    "compact_chain_solver_calls_median": median(compact_calls),
                    "persistent_memory_hits_median": median(values("persistent", "memory_hits")),
                    "portable_chain_memory_hits_median": median(values("chain", "memory_hits")),
                    "compact_chain_memory_hits_median": median(values("compact_chain", "memory_hits")),
                    "direct_wall_ns_median": median(direct_wall),
                    "persistent_wall_ns_median": median(persistent_wall),
                    "portable_chain_wall_ns_median": median(chain_wall),
                    "compact_chain_wall_ns_median": median(compact_wall),
                    "portable_chain_handoff_payload_bytes_median": median(values("chain", "handoff_payload_bytes")),
                    "compact_chain_handoff_payload_bytes_median": median(values("compact_chain", "handoff_payload_bytes")),
                    "persistent_over_direct_wall_ratio_median": median(
                        [reuse / direct for direct, reuse in zip(direct_wall, persistent_wall, strict=True) if direct]
                    ),
                    "portable_chain_over_direct_wall_ratio_median": median(
                        [chain / direct for direct, chain in zip(direct_wall, chain_wall, strict=True) if direct]
                    ),
                    "portable_chain_over_persistent_wall_ratio_median": median(
                        [chain / reuse for reuse, chain in zip(persistent_wall, chain_wall, strict=True) if reuse]
                    ),
                    "compact_chain_over_direct_wall_ratio_median": median(
                        [compact / direct for direct, compact in zip(direct_wall, compact_wall, strict=True) if direct]
                    ),
                    "compact_chain_over_persistent_wall_ratio_median": median(
                        [compact / reuse for reuse, compact in zip(persistent_wall, compact_wall, strict=True) if reuse]
                    ),
                    "compact_chain_over_embedded_wall_ratio_median": median(
                        [compact / embedded for embedded, compact in zip(chain_wall, compact_wall, strict=True) if embedded]
                    ),
                    "transfer_diagnostics_median": {
                        key: median([
                            trial["chain"]["transfer_diagnostics"][key]
                            for trial in trials
                        ])
                        for key in transfer_keys
                    },
                    "all_direct_audits_passed": all(trial["direct"]["audit_passed"] for trial in trials),
                    "all_persistent_audits_passed": all(trial["persistent"]["audit_passed"] for trial in trials),
                    "all_chain_runs_complete": all(trial["chain"]["complete"] for trial in trials),
                    "all_portable_chain_audits_passed": all(trial["chain"]["audit_passed"] for trial in trials),
                    "all_compact_chain_runs_complete": all(trial["compact_chain"]["complete"] for trial in trials),
                    "all_compact_chain_audits_passed": all(trial["compact_chain"]["audit_passed"] for trial in trials),
                },
            }
    return {
        "schema": "strataloop.multiround-chain-experiment.v0.6",
        "parameters": {
            "repeats": repeats,
            "target_count": target_count,
            "variables": variables,
            "solver_budget_units_per_task": SOLVER_BUDGET,
            "conflict_budget": CONFLICT_BUDGET,
            "arms": ["direct", "persistent", "portable_chain_embedded", "portable_chain_content_addressed"],
            "regimes": ["all_compatible", "mixed_transfer", "unrelated_transfer"],
        },
        "groups": groups,
        "scope": "synthetic positive, mixed-transfer and unrelated-transfer controls; evaluator-only labels are excluded from environment inputs; all arms pay the same independent certificate audit; not external generalization",
        "rsi_verified": False,
    }

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--targets", type=int, default=4)
    parser.add_argument("--variables", type=int, default=32)
    args = parser.parse_args()
    print(json.dumps(experiment(args.repeats, args.targets, args.variables), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
