# Scoped SAT witness consumer v0.1

US-10C / US-12. Freeze CI #91 observed summary in evidence/sat-scope-ci91.json.
Stop adding hit-rate learning complexity to the calibration task.
The standalone standard-library consumer scoped_sat.py accepts a receipt and
caller-owned current base, assumptions and revocation set. It checks scope
digest, assignment shape, compatibility and full logical satisfaction.
No solver import. Copying the module does not require the rest of StrataLoop.
The digest binds exact ordered JSON, not semantic equivalence of formulas.
Revocation is a local caller snapshot, not distributed revocation or TOCTOU
protection. Receipt identity is content identity, not a signature. A valid
witness is not authorization, measured speedup, or proof of provenance.
Only SAT certificates are supported. Independent third-party implementation,
artifact replay, real application workload and public release remain open.
Run python -m unittest discover -s tests -p test_scoped_sat.py -v.
