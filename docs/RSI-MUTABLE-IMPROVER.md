# RSI-04 bounded mutable improver genome

Freeze previous CI #96 observations. Two typed policy operators (ranking
recent/mean and exploration rotate/least_seen) form a four-genome search
space. Each evolving generation compares incumbent and its two single-field
mutations on selection episodes, then uses the winner on distinct deployment
episodes. Fixed control spends the same candidate-evaluation count but
keeps its policy unchanged; direct Glucose3 control pays no discovery cost.
Three generations, three seeds, three rotated repeats. Final audit runs
the frozen policy on new larger tasks, without changing genome. All search,
deployment and audit time is reported; incomplete solves are penalized in
selection. Search completion and deployment completion must be inspected
before interpreting wall time. This is finite configuration evolution with
a fixed meta-controller, not self-modification of the meta-controller or
unbounded RSI. No external benchmark or independent replay.
The fixed arm's discarded search is a matched-budget negative control, not
the strongest practical baseline; next compare an inexpensive fixed policy
without discarded meta search. No promotion threshold in CI.
