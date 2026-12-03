# Historical archive audit

CI #104 archive was downloaded and its ZIP digest matched the uploader log.
A separate Python process checked 18,432 colorings, task coverage, reported
completion and timing medians. See evidence/graph-archive-audit-ci104.json.
This is certificate replay, not independent solver execution or independent
human reproduction. The historical ZIP remains an Actions artifact.

For repeatable consumer replay, download the exact archive from run
47021861050, artifact 15679071799, check ZIP SHA-256 against the receipt,
extract graph-composition.json and run:

    python tools/audit_graph_archive.py graph-composition.json --sha256 9d068436f80c5a64b309727b02a32a62e51bb8107da4d4ab7c8d7e9d56ca882e

The new tool additionally checks the cohort digest and uses graph_replay
in bounded per-arm batches. It is tested in CI against a newly generated
report; the digest for that CI self-test is computed locally, so that test
is not an independent historical archive verification.
