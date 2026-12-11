import hashlib
import json
import tempfile
import unittest
import zipfile
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from strataloop.evidence_compiler import compile_archive, research_decision, source_blobs, SOURCES
from strataloop.historical_evidence import ARCHIVE_SHA, REVISION, BLOBS


class EvidenceCompilerTests(unittest.TestCase):
    def test_wrong_archive_digest(self):
        with self.assertRaises(ValueError):
            compile_archive(b"not zip",ARCHIVE_SHA,REVISION,BLOBS)

    def test_extra_archive_member(self):
        buf=BytesIO()
        with zipfile.ZipFile(buf,"w") as z:
            z.writestr("structural-comparison.json","{}")
            z.writestr("extra","")
        raw=buf.getvalue()
        with self.assertRaises(ValueError):
            compile_archive(raw,hashlib.sha256(raw).hexdigest(),REVISION,BLOBS)

    def test_missing_source_binding(self):
        with self.assertRaises(ValueError):
            compile_archive(b"x",hashlib.sha256(b"x").hexdigest(),REVISION,{})

    def test_changed_source_invalidates_historical_hint(self):
        receipt={"schema":"strataloop.research-evidence.v1","source_blobs":BLOBS}
        with patch("strataloop.evidence_compiler.source_blobs",return_value={}):
            self.assertEqual(research_decision(receipt,".")["status"],"stale")

    def test_historical_hint_never_grants_execution(self):
        receipt={"schema":"strataloop.research-evidence.v1","source_blobs":BLOBS,
                 "findings":{m:{"verdict":"reject"} for m in ("bounded","proposal","vf2pp")}}
        with patch("strataloop.evidence_compiler.source_blobs",return_value=BLOBS):
            result=research_decision(receipt,".")
        self.assertEqual(result["avoid_repeating"],["bounded","proposal","vf2pp"])
        self.assertFalse(result["execution_authorized"])

    def test_git_blob_calculation(self):
        with tempfile.TemporaryDirectory() as root:
            for name in SOURCES:
                p=Path(root)/f"src/strataloop/{name}.py"
                p.parent.mkdir(parents=True,exist_ok=True)
                p.write_bytes(b"abc")
            self.assertEqual(set(source_blobs(root).values()),
                             {"f2ba8f84ab5c1bce84a7b441cb1959cfc7093b7f"})
