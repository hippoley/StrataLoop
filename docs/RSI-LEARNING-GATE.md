# RSI learning investment gate v0.1

CI #98 observed one-shot selection net savings on three 128-task planted
SAT workloads. Preserve the summary in evidence/amortization-ci98.json.
The next question is whether paying to learn WHEN to buy discovery is
itself profitable. Train a conservative table on 12 previous episodes,
using measured direct and one-shot costs (including discovery). Require
two positive complete observations in each (size,horizon) bucket with
a 5% margin. Freeze before 12 disjoint-seed evaluation episodes. Compare
direct, always one-shot, fixed horizon >=64, learned table. Charge the
entire training wall time to each standalone learned evaluation, not
divide it by repeated measurement trials. Four rotated repeats. Every
arm executes identical deployment tasks; completion counts must match.
No use of future deployment results in gate decisions. Declared horizon
is known workload metadata, not a forecast model. The threshold and
margin are investigator-chosen. No independent blind benchmark, no
production deployment, no RSI or generalization claim. If learned loses
to simple threshold, retain simple policy and stop growing this gate.
