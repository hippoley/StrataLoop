"""Consumer-owned baseline binding for portable improvement evidence v0.2.

The trusted policy pins exact baseline file bytes, not a producer-supplied
hash. This is integrity checking, not authentication or execution proof.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path
from .portable_evidence import assess, _fields, _unique, _bad_constant

MAX_BYTES=1_000_000


def read_bytes(path):
    with Path(path).open("rb") as f:
        raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:
        raise ValueError("document too large")
    return raw


def decode(raw):
    if type(raw) is not bytes or len(raw)>MAX_BYTES:
        raise ValueError("invalid document bytes")
    return json.loads(raw.decode("utf-8"),object_pairs_hook=_unique,
                      parse_constant=_bad_constant)


def verify(policy_raw, baseline_raw, candidate_raw):
    scope="baseline_bytes_bound_reported_metrics_only"
    try:
        policy=decode(policy_raw)
        _fields(policy,"schema cohort evaluator count targets guards baseline_sha256")
        if policy["schema"]!="strataloop.policy.v0.2":
            raise ValueError("unsupported policy schema")
        expected=policy["baseline_sha256"]
        if not isinstance(expected,str) or not re.fullmatch("[0-9a-f]{64}",expected):
            raise ValueError("invalid baseline digest")
        if type(baseline_raw) is not bytes or len(baseline_raw)>MAX_BYTES:
            raise ValueError("invalid baseline bytes")
        actual=hashlib.sha256(baseline_raw).hexdigest()
        if actual!=expected:
            return {"decision":"incomparable","reasons":["baseline digest mismatch"],"scope":scope}
        baseline=decode(baseline_raw)
        candidate=decode(candidate_raw)
        legacy={k:v for k,v in policy.items() if k!="baseline_sha256"}
        legacy["schema"]="strataloop.policy.v0.1"
        result=assess(legacy,{"schema":"strataloop.evidence.v0.1",
                              "baseline":baseline,"candidate":candidate})
        return {**result,"scope":scope,"baseline_sha256":actual,
                "candidate_sha256":hashlib.sha256(candidate_raw).hexdigest(),
                "policy_sha256":hashlib.sha256(policy_raw).hexdigest()}
    except (ValueError,TypeError,KeyError,OverflowError,RecursionError) as exc:
        return {"decision":"invalid","reasons":[str(exc)],"scope":scope}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("policy","baseline","candidate"):
        p.add_argument("--"+key,required=True)
    a=p.parse_args()
    try:
        result=verify(read_bytes(a.policy),read_bytes(a.baseline),read_bytes(a.candidate))
    except (OSError,ValueError) as exc:
        result={"decision":"invalid","reasons":[str(exc)],"scope":"baseline_bytes_bound_reported_metrics_only"}
    print(json.dumps(result,sort_keys=True,allow_nan=False))
    return 0 if result["decision"]=="accept" else 1


if __name__=="__main__":
    raise SystemExit(main())
