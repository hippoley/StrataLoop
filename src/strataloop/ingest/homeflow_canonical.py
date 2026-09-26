from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Mapping


_OPS = {
    "CREATE_TASK": "create_task",
    "UPDATE_TASK": "update_task",
    "CLONE_TASK": "clone_task",
    "REVISE_NODE": "revise_node",
    "REPLACE_TARGET": "replace_target",
    "CANCEL_TASK": "cancel_task",
    "ANSWER_CLARIFICATION": "answer_clarification",
}


@dataclass(frozen=True)
class CanonicalDelta:
    operation: str | None
    nodes: tuple[tuple[Any, ...], ...]
    has_target_task_ref: bool
    has_target_node_ref: bool
    control_type: str | None
    exclusion_count: int
    grounding: tuple[tuple[str | None, str | None], ...]

    @property
    def core(self) -> tuple[Any, ...]:
        return (
            self.operation,
            self.nodes,
            self.has_target_task_ref,
            self.has_target_node_ref,
            self.control_type,
            self.exclusion_count,
        )


@dataclass(frozen=True)
class DeltaComparison:
    expected: CanonicalDelta
    actual: CanonicalDelta
    mismatches: tuple[str, ...]
    diagnostics: tuple[str, ...]

    @property
    def correct(self) -> bool:
        return not self.mismatches


def normalize_op(value: Any) -> str | None:
    if value is None:
        return None
    raw = str(value).strip()
    if not raw:
        return None
    return _OPS.get(raw.upper(), raw.lower())


def _slot_value(slots: Mapping[str, Any], key: str) -> Any:
    value = slots.get(key)
    if isinstance(value, Mapping) and "value" in value:
        return value.get("value")
    return value


def _norm_text(value: Any) -> str | None:
    if value is None:
        return None
    text = "".join(str(value).casefold().split())
    return text or None


def _stable(value: Any) -> Any:
    if isinstance(value, Mapping):
        return tuple((str(k), _stable(value[k])) for k in sorted(value))
    if isinstance(value, list):
        return tuple(_stable(item) for item in value)
    if isinstance(value, str):
        return value.strip()
    return value


def _canonical_node(node: Mapping[str, Any]) -> tuple[tuple[Any, ...], tuple[str | None, str | None]]:
    target = node.get("target") or {}
    slots = node.get("slots") or {}

    area = target.get("area")
    if area is None:
        area = _slot_value(slots, "area")

    property_name = node.get("property_name") or node.get("property")
    if property_name is None:
        property_name = _slot_value(slots, "property")

    value = node.get("value")
    if value is None:
        value = _slot_value(slots, "value")
    if value is None:
        value = _slot_value(slots, "position")

    entity_name = target.get("entity_name")
    if entity_name is None:
        entity_name = _slot_value(slots, "entity_name")
    if entity_name is None:
        entity_name = _slot_value(slots, "target_mention")

    thing_model = target.get("thing_model")
    if thing_model is None:
        thing_model = _slot_value(slots, "thing_model")

    core = (
        _norm_text(node.get("kind")),
        _norm_text(node.get("intent")),
        _norm_text(area),
        _norm_text(property_name),
        _stable(value),
        _norm_text(node.get("semantic_status")),
        _stable(node.get("constraints") or []),
    )
    grounding = (_norm_text(entity_name), _norm_text(thing_model))
    return core, grounding


def canonicalize_delta(delta: Mapping[str, Any] | None) -> CanonicalDelta:
    delta = delta or {}
    program = delta.get("program") or {}
    node_pairs = [
        _canonical_node(node)
        for node in (delta.get("nodes") or [])
        if isinstance(node, Mapping)
    ]

    excluded = program.get("excluded_entities")
    if excluded is None:
        excluded = program.get("exclude")
    if not isinstance(excluded, list):
        excluded = []

    return CanonicalDelta(
        operation=normalize_op(delta.get("op")),
        nodes=tuple(pair[0] for pair in node_pairs),
        has_target_task_ref=bool(delta.get("target_task_id")),
        has_target_node_ref=bool(delta.get("target_node_id")),
        control_type=_norm_text(program.get("control_type") or program.get("type")),
        exclusion_count=len(excluded),
        grounding=tuple(pair[1] for pair in node_pairs),
    )


def compare_deltas(
    expected: Mapping[str, Any] | None,
    actual: Mapping[str, Any] | None,
) -> DeltaComparison:
    gold = canonicalize_delta(expected)
    pred = canonicalize_delta(actual)

    core_fields = (
        ("operation", gold.operation, pred.operation),
        ("nodes", gold.nodes, pred.nodes),
        ("target_task_ref", gold.has_target_task_ref, pred.has_target_task_ref),
        ("target_node_ref", gold.has_target_node_ref, pred.has_target_node_ref),
        ("control_type", gold.control_type, pred.control_type),
        ("exclusion_count", gold.exclusion_count, pred.exclusion_count),
    )
    mismatches = tuple(
        name for name, expected_value, actual_value in core_fields
        if expected_value != actual_value
    )

    diagnostics = []
    if gold.grounding != pred.grounding:
        diagnostics.append("grounding")
    if normalize_op((expected or {}).get("op")) != normalize_op((actual or {}).get("op")):
        diagnostics.append("raw_operation_family")

    return DeltaComparison(
        expected=gold,
        actual=pred,
        mismatches=mismatches,
        diagnostics=tuple(dict.fromkeys(diagnostics)),
    )


def canonical_json(delta: Mapping[str, Any] | None) -> str:
    canonical = canonicalize_delta(delta)
    return json.dumps(
        {
            "operation": canonical.operation,
            "nodes": canonical.nodes,
            "has_target_task_ref": canonical.has_target_task_ref,
            "has_target_node_ref": canonical.has_target_node_ref,
            "control_type": canonical.control_type,
            "exclusion_count": canonical.exclusion_count,
            "grounding": canonical.grounding,
        },
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
