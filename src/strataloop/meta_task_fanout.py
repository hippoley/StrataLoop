"""Fan one immutable evidence contract out to SAT, Graph and Agent evidence.

This is a cross-domain evidence-consumption experiment. It tests one shared
contract artifact against three domain-specific verifiers; it is not a learned
meta-optimizer and does not establish independent execution proof.
"""
from __future__ import annotations

import hashlib
import inspect
import json
from pathlib import Path
from time import perf_counter_ns
from typing import Callable

from .bound_evidence import verify as verify_bound_evidence
from .environment_chain import (
    EnvironmentArtifact,
    EnvironmentSpec,
    MetricDirection,
    StageExecution,
    run_fanout,
)
from .external_dimacs import parse
from .graph_replay import replay as replay_graph
from .multiround_kernel import MultiRoundKernel


CONTRACT_SCHEMA = "strataloop.cross-domain-evidence-contract.v1"
STAGE_BUDGET_NS = 10_000_000_000


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _code_sha(function: object) -> str:
    return _sha(inspect.getsource(function).encode("utf-8"))


def _json_bytes(value: object) -> bytes:
    return json.dumps(value, sort_keys=True).encode("utf-8")


def _sat_certificate_check(task: dict[str, object], witness: object) -> bool:
    if not isinstance(witness, list):
        return False
    n = task.get("n")
    clauses = task.get("clauses")
    if type(n) is not int or not isinstance(clauses, list) or len(witness) != n:
        return False
    if any(type(bit) is not int or bit not in (0, 1) for bit in witness):
        return False
    return all(
        any(
            (literal > 0 and witness[abs(literal) - 1] == 1)
            or (literal < 0 and witness[abs(literal) - 1] == 0)
            for literal in clause
        )
        for clause in clauses
    )


def _agent_evidence_documents() -> tuple[dict[str, object], bytes, bytes, bytes, str]:
    """Materialize policy-bound evidence from the committed Probe 002 receipt."""
    evidence_path = Path(__file__).resolve().parents[2] / "evidence" / "reality-probe-002.json"
    source = json.loads(evidence_path.read_text(encoding="utf-8"))

    cohort_sha = source["cohort"]["data_sha256"]
    evaluator_revision = source["evaluator"]["revision_sha"]
    count = source["cohort"]["sample_count"]

    baseline = {
        "cohort": cohort_sha,
        "evaluator": evaluator_revision,
        "revision": source["baseline"]["source_revision"],
        "predictions": source["baseline"]["predictions_sha256"],
        "count": count,
        "metrics": source["baseline"]["metrics"],
    }
    candidate_source = source["narrow_candidate"]
    candidate = {
        "cohort": cohort_sha,
        "evaluator": evaluator_revision,
        "revision": candidate_source["source_revision"],
        "predictions": candidate_source["predictions_sha256"],
        "count": count,
        "metrics": candidate_source["metrics"],
    }

    policy_source = source["promotion_policy"]
    policy = {
        "schema": "strataloop.policy.v0.2",
        "cohort": cohort_sha,
        "evaluator": evaluator_revision,
        "count": count,
        "targets": [
            {
                "metric": item["metric"],
                "direction": item["direction"],
                "threshold": item["min_improvement"],
            }
            for item in policy_source["targets"]
        ],
        "guards": [
            {
                "metric": item["metric"],
                "direction": item["direction"],
                "threshold": item["max_regression"],
            }
            for item in policy_source["guards"]
        ],
    }

    baseline_raw = _json_bytes(baseline)
    candidate_raw = _json_bytes(candidate)
    policy["baseline_sha256"] = _sha(baseline_raw)
    policy_raw = _json_bytes(policy)
    return source, policy_raw, baseline_raw, candidate_raw, cohort_sha


def _domain_fixtures() -> dict[str, object]:
    # Small SAT task. The solver never receives a hidden assignment.
    sat_raw = b"p cnf 3 3\n1 0\n-2 0\n3 0\n"
    sat_sha = _sha(sat_raw)

    # Consumer-owned graph tasks and colorings, independently replayed by
    # graph_replay.replay. These are certificates, not solver timing claims.
    graph_tasks = [
        {"id": "triangle-3", "n": 3, "edges": [[0, 1], [1, 2], [0, 2]]},
        {"id": "cycle-4", "n": 4, "edges": [[0, 1], [1, 2], [2, 3], [3, 0]]},
        {"id": "triangle-tail-5", "n": 5, "edges": [[0, 1], [1, 2], [2, 0], [2, 3], [3, 4]]},
        {"id": "star-4", "n": 4, "edges": [[0, 1], [0, 2], [0, 3]]},
    ]
    graph_results = [
        {"id": "triangle-3", "coloring": [0, 1, 2]},
        {"id": "cycle-4", "coloring": [0, 1, 0, 1]},
        {"id": "triangle-tail-5", "coloring": [0, 1, 2, 0, 1]},
        {"id": "star-4", "coloring": [0, 1, 1, 1]},
    ]
    graph_tasks_raw = _json_bytes(graph_tasks)
    graph_results_raw = _json_bytes(graph_results)
    graph_policy_raw = _json_bytes({
        "schema": "strataloop.graph-replay.v0.1",
        "cohort_sha256": _sha(graph_tasks_raw),
    })

    source, policy_raw, baseline_raw, candidate_raw, agent_cohort = _agent_evidence_documents()

    return {
        "sat": {
            "raw": sat_raw,
            "sha256": sat_sha,
            "cohort_sha256": sat_sha,
        },
        "graph": {
            "tasks_raw": graph_tasks_raw,
            "results_raw": graph_results_raw,
            "policy_raw": graph_policy_raw,
            "cohort_sha256": _sha(graph_tasks_raw),
        },
        "agent": {
            "source": source,
            "policy_raw": policy_raw,
            "baseline_raw": baseline_raw,
            "candidate_raw": candidate_raw,
            "cohort_sha256": agent_cohort,
        },
    }


def run_meta_task_fanout(solver: Callable | None = None) -> dict[str, object]:
    """Apply one exact framework artifact to three independent evidence domains."""
    fixtures = _domain_fixtures()
    grader_shas = {
        "sat": _code_sha(_sat_certificate_check),
        "graph": _code_sha(replay_graph),
        "agent": _code_sha(verify_bound_evidence),
    }
    environment_shas = {
        "sat": _code_sha(MultiRoundKernel.run),
        "graph": _code_sha(replay_graph),
        "agent": _code_sha(verify_bound_evidence),
    }
    evaluator_revisions = {
        "sat": "multiround-kernel-certificate-v1",
        "graph": "graph-replay-v0.1",
        "agent": "bound-evidence-reported-metrics-v0.2",
    }

    framework = EnvironmentArtifact.create(
        artifact_id="cross-domain-evidence-contract-v1",
        kind="cross-domain-evidence-contract",
        schema_version="v1",
        producer_environment="strataloop-meta-task-fanout",
        payload={
            "schema": CONTRACT_SCHEMA,
            "contract_version": "1",
            "required_evidence": [
                "cohort_sha256",
                "evaluator_revision",
                "grader_sha256",
                "environment_revision",
                "decision",
            ],
            "rules": {
                "require_sha256": True,
                "require_pinned_cohort": True,
                "require_pinned_grader": True,
                "fail_closed": True,
                "execution_authorized": False,
            },
        },
    )

    specs = (
        EnvironmentSpec(
            environment_id="sat-certificate-consumer",
            domain="sat",
            input_kind="cross-domain-evidence-contract",
            input_schema_version="v1",
            output_kind="sat-certificate-receipt",
            output_schema_version="v1",
            metric_name="sat_certificate_acceptance",
            baseline=0.0,
            frontier=1.0,
            direction=MetricDirection.HIGHER_IS_BETTER,
            cohort_sha256=fixtures["sat"]["cohort_sha256"],
            evaluator_revision=evaluator_revisions["sat"],
            grader_sha256=grader_shas["sat"],
            environment_revision=environment_shas["sat"],
            budget_ns=STAGE_BUDGET_NS,
        ),
        EnvironmentSpec(
            environment_id="graph-certificate-consumer",
            domain="graph-coloring",
            input_kind="cross-domain-evidence-contract",
            input_schema_version="v1",
            output_kind="graph-replay-receipt",
            output_schema_version="v1",
            metric_name="graph_certificate_acceptance",
            baseline=0.0,
            frontier=1.0,
            direction=MetricDirection.HIGHER_IS_BETTER,
            cohort_sha256=fixtures["graph"]["cohort_sha256"],
            evaluator_revision=evaluator_revisions["graph"],
            grader_sha256=grader_shas["graph"],
            environment_revision=environment_shas["graph"],
            budget_ns=STAGE_BUDGET_NS,
        ),
        EnvironmentSpec(
            environment_id="agent-evidence-consumer",
            domain="agent-action-evidence",
            input_kind="cross-domain-evidence-contract",
            input_schema_version="v1",
            output_kind="agent-evidence-receipt",
            output_schema_version="v1",
            metric_name="agent_evidence_policy_acceptance",
            baseline=0.0,
            frontier=1.0,
            direction=MetricDirection.HIGHER_IS_BETTER,
            cohort_sha256=fixtures["agent"]["cohort_sha256"],
            evaluator_revision=evaluator_revisions["agent"],
            grader_sha256=grader_shas["agent"],
            environment_revision=environment_shas["agent"],
            budget_ns=STAGE_BUDGET_NS,
        ),
    )

    details: dict[str, dict[str, object]] = {}

    def execute(spec: EnvironmentSpec, contract: dict[str, object]) -> StageExecution:
        started = perf_counter_ns()
        rules = contract.get("rules") if isinstance(contract, dict) else None
        contract_valid = (
            contract.get("schema") == CONTRACT_SCHEMA
            and isinstance(rules, dict)
            and rules.get("require_sha256") is True
            and rules.get("require_pinned_cohort") is True
            and rules.get("require_pinned_grader") is True
            and rules.get("fail_closed") is True
            and rules.get("execution_authorized") is False
        )
        if not contract_valid:
            return StageExecution(
                None, 0.0, perf_counter_ns() - started,
                deliverable_valid=False,
                failure_reason="shared evidence contract is invalid",
            )

        if spec.domain == "sat":
            fixture = fixtures["sat"]
            task = parse(fixture["raw"], fixture["sha256"])
            kernel = (
                MultiRoundKernel(capacity=4)
                if solver is None
                else MultiRoundKernel(solver=solver, capacity=4)
            )
            result = kernel.run(
                fixture["raw"],
                fixture["sha256"],
                budget=4,
                conflicts=20000,
            )
            valid = (
                result["status"] == "SAT_VERIFIED"
                and _sat_certificate_check(task, result["witness"])
            )
            output = {
                "domain": "sat",
                "decision": "accept" if valid else "reject",
                "cohort_sha256": fixture["cohort_sha256"],
                "grader_sha256": grader_shas["sat"],
                "evaluator_revision": evaluator_revisions["sat"],
                "solver_calls": sum(event.get("phase") == "execute" for event in result["events"]),
                "witness_sha256": _sha(_json_bytes(result["witness"])) if result["witness"] is not None else None,
                "scope": "SAT certificate correctness; not execution proof",
            }
            details[spec.environment_id] = output
            return StageExecution(
                output, 1.0 if valid else 0.0, perf_counter_ns() - started,
                deliverable_valid=valid,
                failure_reason=None if valid else "SAT certificate failed independent verification",
            )

        if spec.domain == "graph-coloring":
            fixture = fixtures["graph"]
            result = replay_graph(
                fixture["policy_raw"],
                fixture["tasks_raw"],
                fixture["results_raw"],
            )
            valid = result.get("decision") == "accept"
            output = {
                "domain": "graph-coloring",
                "decision": result.get("decision"),
                "metrics": result.get("metrics"),
                "cohort_sha256": fixture["cohort_sha256"],
                "grader_sha256": grader_shas["graph"],
                "evaluator_revision": evaluator_revisions["graph"],
                "results_sha256": result.get("results_sha256"),
                "scope": result.get("scope"),
            }
            details[spec.environment_id] = output
            return StageExecution(
                output, 1.0 if valid else 0.0, perf_counter_ns() - started,
                deliverable_valid=valid,
                failure_reason=None if valid else "graph replay rejected certificate coverage",
            )

        if spec.domain == "agent-action-evidence":
            fixture = fixtures["agent"]
            result = verify_bound_evidence(
                fixture["policy_raw"],
                fixture["baseline_raw"],
                fixture["candidate_raw"],
            )
            valid = result.get("decision") == "accept"
            output = {
                "domain": "agent-action-evidence",
                "decision": result.get("decision"),
                "benefits": result.get("benefits"),
                "cohort_sha256": fixture["cohort_sha256"],
                "grader_sha256": grader_shas["agent"],
                "evaluator_revision": evaluator_revisions["agent"],
                "baseline_sha256": result.get("baseline_sha256"),
                "candidate_sha256": result.get("candidate_sha256"),
                "scope": result.get("scope"),
                "source_probe_id": fixture["source"]["probe_id"],
                "production_promoted": False,
            }
            details[spec.environment_id] = output
            return StageExecution(
                output, 1.0 if valid else 0.0, perf_counter_ns() - started,
                deliverable_valid=valid,
                failure_reason=None if valid else "agent evidence policy did not accept the candidate",
            )

        raise ValueError(f"unknown fanout domain: {spec.domain}")

    receipt = run_fanout(
        "cross-domain-evidence-fanout-v1",
        specs,
        framework,
        execute,
    )

    branches = []
    for spec, branch in zip(specs, receipt.branches, strict=True):
        stage = branch.stages[0]
        branches.append({
            "environment_id": spec.environment_id,
            "domain": spec.domain,
            "complete": branch.complete,
            "status": stage.status.value,
            "metric_name": stage.metric_name,
            "metric_value": stage.metric_value,
            "frontier_score": stage.frontier_score,
            "cohort_sha256": stage.cohort_sha256,
            "evaluator_revision": stage.evaluator_revision,
            "grader_sha256": stage.grader_sha256,
            "input_artifact_sha256": stage.input_artifact_sha256,
            "output_artifact_sha256": stage.output_artifact_sha256,
            "result": details.get(spec.environment_id),
        })

    same_framework = all(
        item["input_artifact_sha256"] == framework.artifact_sha256
        for item in branches
    )
    distinct_cohorts = len({item["cohort_sha256"] for item in branches}) == len(branches)
    distinct_graders = len({item["grader_sha256"] for item in branches}) == len(branches)

    return {
        "schema": "strataloop.meta-task-evidence-fanout.v0.1",
        "framework_artifact_sha256": framework.artifact_sha256,
        "complete": receipt.complete,
        "same_framework_artifact_for_all_domains": same_framework,
        "independent_cohort_digests": distinct_cohorts,
        "distinct_grader_revisions": distinct_graders,
        "branches": branches,
        "rsi_verified": False,
        "scope": "one immutable evidence contract consumed by three domain-specific verifiers; not a learned meta-optimizer",
        "limits": [
            "SAT and Graph branches verify certificates, not physical execution.",
            "Agent branch verifies reported metrics against a consumer-pinned baseline; it is not an execution replay.",
            "The domains use distinct cohorts and graders, but this is a small contract-consumption probe, not proof of broad generalization.",
            "No production authority or execution permission is granted.",
        ],
    }


def main() -> None:
    print(json.dumps(run_meta_task_fanout(), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
