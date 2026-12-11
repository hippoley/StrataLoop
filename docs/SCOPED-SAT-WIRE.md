# Scoped SAT canonical wire profile v0.1

The conformance envelope is {"context":...,"receipt":...}, serialized as
compact sorted-key ASCII JSON. Only canonical bytes are accepted, with a
1,000,000-byte bound. Parse then reserialize and compare exact bytes before
semantic validation. Duplicate fields, whitespace, alternate number spellings,
escaped ASCII keys and noncanonical order are rejected. This intentionally
restricts input rather than implementing a general RFC 8785 parser.
For the accepted domain of fixed ASCII keys, digests and bounded integers,
both serializers agree. The Python and Node semantic verifiers remain
available for trusted parsed input. The combined envelope is a TEST transport:
a production consumer must construct its own trusted context, never accept
producer-supplied revocation state as authority. No signature, freshness or
atomic revocation guarantee. Deeply nested malicious inputs may hit runtime
limits; this is not a hardened network service. Both implementations remain
same-project reference code, not external adoption.

Run python -m unittest discover -s tests -p test_scoped_wire.py -v
and node conformance/scoped_sat/verify.mjs. Frozen vectors include the 13
semantic cases plus 12 malformed wire cases. CI #93 previously confirmed
13 semantic vectors in both languages.
