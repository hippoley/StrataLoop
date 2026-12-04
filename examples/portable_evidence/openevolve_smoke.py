"""Offline OpenEvolve transport smoke test; no evolution or execution proof.

Use the real, pinned upstream EvaluationResult class, not a local replacement.
Reuse the existing consumer-owned bound evidence verifier and example fixtures.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
from strataloop.bound_evidence import verify
from strataloop.portable_evidence import load_document
from strataloop.sat_probe import digest
from strataloop.sat_discovery import workload, measure

KEY = "strataloop-candidate.json"


def encode(value):
    return json.dumps(value, sort_keys=True, allow_nan=False).encode("utf-8")


def consume(result, policy_raw, baseline_raw):
    # Ranking metrics are deliberately not an authority for admission.
    raw = result.artifacts.get(KEY)
    if isinstance(raw, str):
        raw = raw.encode("utf-8")
    return verify(policy_raw, baseline_raw, raw)


def measured_cases(result_type):
    """Consumer runs existing deterministic SAT probes; no candidate code execution."""
    receipts = {}
    for name, shifted in (("stable", False), ("shift", True)):
        tasks = workload(1701, shifted)
        observed = measure(tasks)
        snapshots = {}
        for mode in ("fresh", "reuse"):
            arm = observed["arms"][mode]
            snapshots[mode] = {
                "cohort": observed["cohort_sha256"], "evaluator": "sat-discovery-literal-inspections-v1",
                "revision": mode, "predictions": digest(arm["rows"]), "count": len(tasks),
                "metrics": {"cost": arm["literal_inspections"], "correctness": 1},
            }
        baseline = encode(snapshots["fresh"])
        policy = encode({"schema": "strataloop.policy.v0.2",
                         "cohort": observed["cohort_sha256"],
                         "evaluator": "sat-discovery-literal-inspections-v1", "count": len(tasks),
                         "baseline_sha256": hashlib.sha256(baseline).hexdigest(),
                         "targets": [{"metric": "cost", "direction": "lower_is_better", "threshold": 1}],
                         "guards": [{"metric": "correctness", "direction": "higher_is_better", "threshold": 0}]})
        envelope = result_type(metrics={"combined_score": 1.0},
                               artifacts={KEY: encode(snapshots["reuse"])})
        receipt = consume(envelope, policy, baseline)
        assert receipt["decision"] == ("reject" if shifted else "accept"), receipt
        receipts[name] = {"receipt": receipt, "evidence": observed,
                          "policy": json.loads(policy), "baseline": snapshots["fresh"],
                          "candidate": snapshots["reuse"]}
    return receipts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream_module", type=Path)
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location("oe_evaluation_result", args.upstream_module)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    result_type = module.EvaluationResult
    root = Path(__file__).resolve().parents[2]
    evidence = load_document(root / "examples/portable_evidence/evidence.json")
    policy = load_document(root / "examples/portable_evidence/policy.json")
    baseline_raw = encode(evidence["baseline"])
    policy.update(schema="strataloop.policy.v0.2",
                  baseline_sha256=hashlib.sha256(baseline_raw).hexdigest())
    policy_raw = encode(policy)
    good = encode(evidence["candidate"])
    bad = dict(evidence["candidate"], metrics={"cost": 8, "correctness": 0})
    cases = {
        "valid_report": result_type(metrics={"combined_score": 0.0}, artifacts={KEY: good}),
        "regression_despite_high_score": result_type(metrics={"combined_score": 1.0}, artifacts={KEY: encode(bad)}),
        "missing_evidence": result_type(metrics={"combined_score": 1.0}),
        "invalid_json": result_type(metrics={"combined_score": 1.0}, artifacts={KEY: b"{}"}),
    }
    receipts = {name: consume(result, policy_raw, baseline_raw) for name, result in cases.items()}
    receipts["tampered_baseline"] = consume(cases["valid_report"], policy_raw, baseline_raw + b" ")
    expected = {"valid_report": "accept", "regression_despite_high_score": "reject",
                "missing_evidence": "invalid", "invalid_json": "invalid",
                "tampered_baseline": "incomparable"}
    assert {k: v["decision"] for k, v in receipts.items()} == expected, receipts
    print(json.dumps({"scope": "upstream transport smoke test; reported metrics only",
                      "receipts": receipts, "measured_sat": measured_cases(result_type), "rsi_verified": False}, sort_keys=True))


if __name__ == "__main__":
    main()
