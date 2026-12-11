# US-10: preserve negative result and isolate duplicate verification

CI #88 ran all five jobs successfully and uploaded the full report. The checked
log summary is preserved in evidence/sat-incremental-ci88.json, including the
archive digest reported by the uploader. Archive bytes were not independently
downloaded. The original cache was slower than native incremental on stable
and drift controls; independent difference was small. Do not promote it.

Code inspection shows cache hits verified the same witness twice. The new
cache_single_check arm removes only the duplicate check, retaining mandatory
validation before reuse and validation after fresh search. The old arm is
preserved for causal comparison. Tests assert identical rows and the exact
difference in validation calls. Nine rotated trials on the same calibration
cohorts compare native, original cache, and single-check cache; the CI job
records raw report and summary. Not a held-out experiment or RSI claim.
No timing threshold gates CI. If speedup appears, reproduce on harder matched
held-out families before promotion; if not, stop adding cache mechanisms.
