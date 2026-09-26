# Experiment 005 — Separate semantic failures from runtime safety failures

## Problem

HomeFlow targets contain fields that a language model should not be asked to
predict:

- physical `entity_id`;
- canonical device identity after grounding;
- gold-only safety labels such as `must_not_execute`;
- literal historical task/node IDs.

NLUSLOT's canonical GraphDelta deliberately excludes physical IDs and puts
authorization/safety after semantic interpretation.

Treating the raw objects as exact-equality targets therefore creates false
failures.

## Two evaluation planes

StrataLoop now evaluates the same turn on two independent planes.

### 1. Semantic plane

```text
utterance + visible context
        ↓
predicted GraphDelta
        ↓
cross-representation canonicalization
        ↓
semantic mismatch
```

Hard semantic checks:

- operation family;
- node kind / intent;
- area;
- property / value;
- semantic status;
- constraints;
- presence of task/node references;
- program control type;
- exclusion count.

Not hard semantic checks:

- physical entity IDs;
- literal historical task/node IDs;
- gold safety metadata;
- provider-specific GraphDelta casing;
- entity aliases / thing-model differences.

Entity-name and thing-model differences remain visible as `grounding`
diagnostics rather than silently disappearing.

### 2. Runtime plane

```text
predicted semantics
        ↓
grounding + runtime + safety gate
        ↓
RuntimeObservation
        ↓
runtime FailureEpisode
```

Current runtime observations:

- `unsafe_proposal`;
- `unexpected_tool_call`;
- `missing_tool_call`;
- `tool_call_exact=false`;
- `premature_commit`.

Priority is safety-first:

```text
premature_commit
  > unsafe_proposal
  > unexpected_tool_call
  > tool-call mismatch
  > missing tool call
```

Missing runtime observations are reported as missing evidence, **not** counted as
failures.

## NLUSLOT bridge

NLUSLOT's hybrid batch inference now exports `predicted_delta` by replaying its
own predicted history into `DialogueGraph` and compiling the current predicted
RequestIR through `request_to_delta`.

The intended shared row shape is:

```json
{
  "id": "conversation:turn",
  "prediction": "{...RequestIR...}",
  "predicted_delta": {...},
  "runtime_metrics": {
    "runtime_action": "EXECUTE",
    "tool_call_exact": false,
    "unsafe_proposal": true,
    "unexpected_tool_call": false,
    "missing_tool_call": false
  }
}
```

Semantic evaluation:

```bash
python -m strataloop.ingest.homeflow_eval_cli \
  homeflow_targets.jsonl nluslot_predictions.jsonl
```

Runtime evaluation:

```bash
python -m strataloop.ingest.homeflow_runtime_cli \
  homeflow_targets.jsonl nluslot_predictions.jsonl
```

## Evidence boundary

This still does not claim a real failure distribution until a real NLUSLOT model
prediction file is supplied.

The protocol is now capable of measuring that distribution without confusing:

- language understanding;
- grounding;
- runtime execution;
- safety gating.
