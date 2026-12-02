# US-10 SAT positive control v0.1

Run from installed checkout:

```sh
python -m strataloop.sat_probe > /tmp/sat-report.json
python -m strataloop.sat_probe --verify /tmp/sat-report.json
python -m unittest discover -s tests -p test_sat_probe.py -v
```

The report contains the generated formulas, witness certificates, per-task
literal inspection counts and cohort digest. The replay regenerates the
workload and recomputes both strategies and all report fields. A modified
total, witness or formula cannot pass reference replay unless it describes
a different valid parameterized experiment; the consumer must pin expected
parameters and cohort for comparisons.

This is deliberately a positive control: unit clauses fix a unique witness
per family. These instances are easy, not evidence of NP-hardness in practice.
The exhaustive baseline is weak. Reuse is fixed, not adaptive or recursive.
Only literal inspections are counted; bookkeeping, memory and wall-time
are excluded. Replay uses the same implementation, not an independent
consumer. No general speedup, competitive SAT performance or RSI claim.

Next: pre-register held-out structural families with drift, no-reuse and
negative controls; compare a mature incremental SAT solver, record actual
resource costs, and independently check certificates. Only then evaluate
adaptive learning placement against fixed strategies. Keep portable evidence
policy separate from candidate reports.
