"""Offline comparison of reported improvement evidence against caller-owned policy.

This checks consistency, not authenticity, execution, or deployment authority.
"""
import argparse
import json
import math
from pathlib import Path

from .evidence import (
    ProbeSnapshot, RealityDeltaReceipt, MetricGate, MetricDirection,
    PromotionGate,
)


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key: " + key)
        result[key] = value
    return result


def _bad_constant(value):
    raise ValueError("nonfinite JSON constant: " + value)


def load_document(path):
    return json.loads(Path(path).read_text(encoding="utf-8"),
                      object_pairs_hook=_unique, parse_constant=_bad_constant)


def _fields(obj, names):
    if not isinstance(obj, dict) or set(obj) != set(names.split()):
        raise ValueError("unexpected or missing fields: " + names)


def _identifier(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("nonempty identifier required")
    return value


def _number(value):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("finite numeric value required")
    return value


def _snapshot(obj):
    _fields(obj, "cohort evaluator revision predictions count metrics")
    if type(obj["count"]) is not int or obj["count"] < 1:
        raise ValueError("positive integer count required")
    if not isinstance(obj["metrics"], dict):
        raise ValueError("metrics object required")
    metrics = {_identifier(k): _number(v) for k, v in obj["metrics"].items()}
    return ProbeSnapshot("portable-v0.1", _identifier(obj["cohort"]),
                         _identifier(obj["predictions"]), _identifier(obj["revision"]),
                         _identifier(obj["evaluator"]), obj["count"], metrics)


def assess(policy, evidence):
    """Policy must come from a trusted caller, never the candidate."""
    _fields(policy, "schema cohort evaluator count targets guards")
    _fields(evidence, "schema baseline candidate")
    if policy["schema"] != "strataloop.policy.v0.1" or evidence["schema"] != "strataloop.evidence.v0.1":
        raise ValueError("unsupported schema")
    cohort, evaluator = _identifier(policy["cohort"]), _identifier(policy["evaluator"])
    count = policy["count"]
    if type(count) is not int or count < 1:
        raise ValueError("invalid policy count")
    base, candidate = _snapshot(evidence["baseline"]), _snapshot(evidence["candidate"])
    seen = set()
    def gates(items, target):
        if not isinstance(items, list):
            raise ValueError("gate list required")
        result = []
        for item in items:
            _fields(item, "metric direction threshold")
            name = _identifier(item["metric"])
            if name in seen:
                raise ValueError("duplicate gate metric")
            seen.add(name)
            threshold = _number(item["threshold"])
            if threshold < 0 or (target and threshold == 0):
                raise ValueError("target must require positive gain; guard must be nonnegative")
            result.append(MetricGate(name, MetricDirection(item["direction"]),
                                     min_improvement=threshold if target else 0,
                                     max_regression=0 if target else threshold, target=target))
        return tuple(result)
    targets, guards = gates(policy["targets"], True), gates(policy["guards"], False)
    if not targets or not guards:
        raise ValueError("at least one target and guard required")
    for snapshot in (base, candidate):
        if (snapshot.data_sha256, snapshot.evaluator_revision, snapshot.sample_count) != (cohort, evaluator, count):
            return {"decision": "incomparable", "reasons": ["policy identity mismatch"],
                    "scope": "reported_metrics_only"}
    result = PromotionGate(targets, guards).assess(RealityDeltaReceipt(base, candidate))
    return {"decision": result.decision.value, "reasons": list(result.reasons),
            "benefits": dict(result.normalized_benefits), "scope": "reported_metrics_only"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy", required=True)
    parser.add_argument("--evidence", required=True)
    args = parser.parse_args()
    try:
        result = assess(load_document(args.policy), load_document(args.evidence))
    except (ValueError, TypeError, KeyError, OverflowError, OSError) as exc:
        result = {"decision": "invalid", "reasons": [str(exc)], "scope": "reported_metrics_only"}
    print(json.dumps(result, allow_nan=False, sort_keys=True))
    return 0 if result["decision"] == "accept" else 1


if __name__ == "__main__":
    raise SystemExit(main())
