# Prospective arithmetic conformance kit (experimental)

Run `node conformance/prospective/verify.mjs` with Node 22, no npm install.
Python: `python -m unittest discover -s tests -p test_prospective_conformance.py -v`
after installing the local package. Both consume the same 17 fixed vectors.
Synthetic costs and positive controls are not measured gains.

Scope: parsed JSON with safe integer summaries and simple rules; exact
integer accumulation uses BigInt. Python accepts larger exact integers;
this kit does not claim full wire or schema equivalence. JS JSON.parse
loses duplicate keys and integer lexical distinctions. Do not expose
this reference as an untrusted wire validator. It does not check SAT
certificates, authenticate timing or authorize execution. Existing
prospective_sat_review remains the Python certificate consumer.
Next: real runtime-exported vectors, raw-wire integer/duplicate-key
semantics, and independent external consumer review. No adoption claim.
