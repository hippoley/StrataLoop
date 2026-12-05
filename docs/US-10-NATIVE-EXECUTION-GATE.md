# US-10 native solver execution gate

Pin python-sat 1.8.dev30 for the optional experiment. CI must explicitly import
Glucose3, execute the native solver tests, generate the full report, check
coverage and SAT witnesses, and upload the JSON artifact. Incremental arms
enable Glucose's incr flag; the fresh arm does not. The comparison of cache
versus native incremental holds that flag constant.

Local: python -m pip install -e '.[sat]'
python -m unittest discover -s tests -p test_sat_incremental.py -v
python -m strataloop.sat_incremental --repeats 3 > sat-incremental.json
python tools/summarize_sat.py sat-incremental.json

No speed threshold in CI: runner timings are noisy. The summary checks
reported witnesses and coverage, not authenticity of measured times.
Stable/drift/independent are calibration controls, not held-out evidence.
No RSI or competitive solver claim. Preserve negative results.
