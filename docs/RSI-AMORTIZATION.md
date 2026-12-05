# RSI cost boundary: discovery amortization

CI #97 evolving genomes cost 4.09–5.40x direct Glucose3 for the observed
synthetic workloads; reject deployment. Preserve the observation rather
than tune the same experiment until positive.

New control compares direct Glucose3, a fixed rotating two-candidate
selection policy which actually deploys its winner (no discarded meta
search), and one-shot selection of four solvers on a separate calibration
cohort, then frozen deployment. All arms solve identical batches. Charge
discovery, repeated selection, certificate checks and deployment. Inspect
completion counts before comparing time. Prefix curves at 1/2/4/8/16
batches are descriptive; no audit-driven choice or guaranteed break-even.
Three seeds, six rotated trials, 120 variables, 128 deployment tasks/seed.
No external blind benchmark, hard wall-time cap, memory measurement, or
recursive improvement claim. If no amortized benefit, stop expanding this
finite solver-selection space and target workloads with measured headroom.
The fixed policy still repeats the same calibration and is not a claim of
best available algorithm selection; one-shot is the stronger cheap control.
