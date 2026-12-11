# Scoped SAT interoperability profile v0.1

Two implementations, Python and Node, consume 13 frozen vectors. Expected
decisions are explicit, not produced by invoking either verifier. Run
python -m unittest discover -s tests -p test_scoped_conformance.py -v
and node conformance/scoped_sat/verify.mjs.

Accepted semantic input uses ASCII fixed keys/schema, lowercase 64-char
hex digests, integer literals/assignments, ordered arrays. Digest uses sorted
keys, compact UTF-8 JSON, SHA-256. This restricted subset agrees with RFC
8785 for valid input; this is NOT a general JCS implementation. JSON transport
must reject duplicate keys and noninteger numeric spellings before parsing;
the Node example consumes trusted parsed fixtures, not arbitrary wire bytes.
Python distinguishes 1.0 from 1; JavaScript does not after parsing. Wire-level
conformance remains open. Malformed receipt is invalid before revocation;
revocation precedes scope and compatibility checks for well-formed receipts.
No signatures, freshness, authorization or atomic revocation checks.

References: RFC 8785 https://www.rfc-editor.org/rfc/rfc8785.html ;
in-toto predicate guidance https://github.com/in-toto/attestation/blob/main/docs/new_predicate_guidelines.md .
Prefer existing attestation envelopes if provenance is needed; no new
signature format. Both implementations are authored within this project:
cross-language conformance is not independent third-party adoption.
