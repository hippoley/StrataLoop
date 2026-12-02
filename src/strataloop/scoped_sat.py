"""Standalone reference consumer for scoped SAT witnesses.

Trust the caller's current formula and revocation set, not the receipt.
This checks logical validity, not producer identity or execution cost.
"""
import hashlib
import json
import re


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def _hex(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def validate_formula(n, clauses):
    if type(n) is not int or not 1 <= n <= 100000:
        raise ValueError("invalid variable count")
    if not isinstance(clauses, list):
        raise ValueError("clauses must be a list")
    for clause in clauses:
        if not isinstance(clause, list) or any(type(x) is not int or not 1 <= abs(x) <= n for x in clause):
            raise ValueError("invalid literal")


def satisfies(clauses, assignment):
    return all(any((assignment[abs(x)-1] == 1) == (x > 0) for x in clause) for clause in clauses)


def verify(receipt, *, n, base, assumptions, revoked):
    """Return a non-authorizing validity decision against current trusted context."""
    try:
        validate_formula(n, base)
        validate_formula(n, [assumptions])
        if not isinstance(revoked, (set, frozenset)) or not all(_hex(v) for v in revoked):
            raise ValueError("revocations must be a set")
        if not isinstance(receipt, dict) or set(receipt) != {"schema", "base_sha256", "assignment"}:
            raise ValueError("receipt fields")
        if receipt["schema"] != "strataloop.scoped-sat.v0.1":
            raise ValueError("schema")
        a = receipt["assignment"]
        if not _hex(receipt["base_sha256"]) or not isinstance(a, list) or len(a) != n or any(type(v) is not int or v not in (0, 1) for v in a):
            raise ValueError("invalid receipt payload")
        identity = digest(receipt)
        if identity in revoked:
            return {"decision": "revoked", "receipt_sha256": identity}
        if receipt["base_sha256"] != digest({"n": n, "base": base}):
            return {"decision": "scope_mismatch"}
        if not satisfies([[v] for v in assumptions], a):
            return {"decision": "incompatible"}
        if not satisfies(base, a):
            return {"decision": "invalid_witness"}
        return {"decision": "valid_witness", "receipt_sha256": identity}
    except (ValueError, TypeError, OverflowError, RecursionError):
        return {"decision": "invalid"}
