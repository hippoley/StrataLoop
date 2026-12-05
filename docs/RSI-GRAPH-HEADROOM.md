# RSI-07: graph workload headroom and transfer boundary

CI #100 completed 4,608 graph deployments, with decoded coloring checks.
One-shot solver selection was slower than direct Glucose3 for all three
seeds. This rejects this deployment strategy on these workloads only.
The earlier experiment name graph_transfer is historical: it selects
again on target calibration, not a transfer of a source-trained policy.
The additional graph certificate validation occurs outside timed arms;
therefore the reported costs are not full independent validation costs.

Next probe: related graphs with shared edges, stable or drifting
constraints. Compare native greedy coloring, verified reuse with fallback,
and a fresh SAT baseline. Do not claim NP-hardness of the sampled instances
or novelty of greedy coloring. Keep per-task completion, certificate
verification and end-to-end cost in every arm. A reuse benefit is not RSI.
Stop if a cheap native baseline removes the headroom. External benchmark
and non-author reproduction remain required before promotion.
