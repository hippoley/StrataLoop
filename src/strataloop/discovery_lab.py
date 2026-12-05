"""Finite hypothesis discrimination laboratory; not open-ended RSI.

A version space contains deterministic hypotheses about a binary oracle.
Probe outcomes eliminate incompatible hypotheses. Costs are declared probe
units, not wall time. The oracle is hidden from the selector.
"""
from math import log2
from .sat_probe import digest


def select_probe(hypotheses, probes, remaining):
    """Choose maximum expected entropy reduction per declared cost."""
    ranked = []
    for name, cost in probes.items():
        if cost > remaining:
            continue
        n = len(hypotheses)
        yes = sum(h[name] for h in hypotheses.values())
        p = yes / n
        gain = -sum(x * log2(x) for x in (p, 1-p) if x)
        if gain > 0:
            ranked.append((gain / cost, name))
    return min(ranked, key=lambda x: (-x[0], x[1]))[1] if ranked else None


def discover(hypotheses, probes, oracle, budget, *, strategy="information"):
    if type(budget) is not int or budget < 0 or not hypotheses:
        raise ValueError("invalid budget or empty hypothesis space")
    if strategy not in ("information", "fixed"):
        raise ValueError("unknown strategy")
    if any(type(c) is not int or c <= 0 for c in probes.values()):
        raise ValueError("invalid probe cost")
    if any(set(h) != set(probes) or any(type(v) is not bool for v in h.values())
           for h in hypotheses.values()):
        raise ValueError("invalid hypothesis predictions")
    active = {k: dict(v) for k, v in hypotheses.items()}
    available = dict(probes)
    ledger = []
    spent = 0
    while len(active) > 1:
        affordable = {k: c for k, c in available.items() if c <= budget-spent}
        name = (select_probe(active, affordable, budget-spent)
                if strategy == "information" else min(affordable, default=None))
        if name is None:
            break
        cost = available.pop(name)
        spent += cost
        outcome = oracle(name)
        if type(outcome) is not bool:
            raise ValueError("invalid oracle outcome")
        before = sorted(active)
        active = {k: h for k, h in active.items() if h[name] == outcome}
        ledger.append({"probe": name, "cost": cost, "outcome": outcome,
                       "before": before, "survivors": sorted(active),
                       "eliminated": sorted(set(before)-set(active))})
        if not active:
            break
    return {"schema": "strataloop.discovery.v0.1",
            "scope_sha256": digest([hypotheses, probes]),
            "strategy": strategy, "budget": budget, "spent": spent,
            "ledger": ledger, "survivors": sorted(active),
            "status": "MODEL_MISMATCH" if not active else
                      "IDENTIFIED" if len(active) == 1 else "UNRESOLVED",
            "rsi_verified": False}


def experiment():
    # Exhaustively compare all eight hidden Boolean worlds. Fixed ordering
    # spends on an uninformative control first; this is a positive control.
    probes = {"a_control": 1, "b_expensive": 4, "c_bit0": 1,
              "d_bit1": 1, "e_bit2": 1}
    hypotheses = {str(i): {"a_control": True, "b_expensive": bool(i & 1),
                           "c_bit0": bool(i & 1), "d_bit1": bool(i & 2),
                           "e_bit2": bool(i & 4)} for i in range(8)}
    return {"scope": "synthetic finite discrimination positive control",
            "worlds": {k: {s: discover(hypotheses, probes, h.__getitem__, 8,
                                       strategy=s)
                           for s in ("fixed", "information")}
                       for k, h in hypotheses.items()},
            "rsi_verified": False}


if __name__ == "__main__":
    import json
    print(json.dumps(experiment(), sort_keys=True, allow_nan=False))
