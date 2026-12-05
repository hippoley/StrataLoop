import hashlib
import tempfile
import unittest
from pathlib import Path
from strataloop.sat_knowledge import SatKnowledge

def raw(clauses,n=3):
    return (f"p cnf {n} {len(clauses)}\n"+"".join(" ".join(map(str,c))+" 0\n" for c in clauses)).encode()

def run(store,data):
    return store.solve(data,hashlib.sha256(data).hexdigest())

class SatKnowledgeTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"knowledge.db"
        self.a=raw([[1,-2],[2,3],[-3]])
        self.b=raw([[-1],[1,3],[-3,2]])
    def native(self,task,conflicts):
        return {"status":"SAT_VERIFIED","witness":[1,1,0]}
    def forbidden(self,*args,**kwargs):
        self.fail("unexpected native call")
    def test_reopen_exact_and_structural(self):
        self.assertEqual(run(SatKnowledge(self.path,self.native),self.a)["route"],"native")
        store=SatKnowledge(self.path,self.forbidden)
        self.assertEqual(run(store,self.a)["route"],"exact")
        result=run(store,self.b)
        self.assertEqual(result["route"],"structural")
        self.assertEqual(result["witness"],[0,1,1])
        self.assertFalse(result["execution_authorized"])
    def test_unrelated_fallback(self):
        run(SatKnowledge(self.path,self.native),self.a)
        result=run(SatKnowledge(self.path,lambda task,conflicts:{"status":"SAT_VERIFIED","witness":[1,0]}),raw([[1]],2))
        self.assertEqual(result["route"],"native")
    def test_corrupt_entry_never_reused(self):
        s=SatKnowledge(self.path,self.native)
        run(s,self.a)
        with s.store.transaction() as db:
            db.execute("UPDATE sat_archive SET payload='{}'")
        r=run(s,self.a)
        self.assertEqual(r["route"],"native")
        self.assertEqual(r["invalid_entries"],1)
    def test_unresolved_is_not_saved(self):
        s=SatKnowledge(self.path,lambda task,conflicts:{"status":"UNRESOLVED","witness":None})
        self.assertFalse(run(s,self.a)["saved"])
    def test_invalid_native_witness_rejected(self):
        s=SatKnowledge(self.path,lambda task,conflicts:{"status":"SAT_VERIFIED","witness":[0,0,0]})
        with self.assertRaises(ValueError):
            run(s,self.a)


    def test_revoked_formula_cannot_be_repopulated(self):
        s=SatKnowledge(self.path,self.native)
        first=run(s,self.a)
        s.revoke_formula(first["formula_sha256"])
        result=run(SatKnowledge(self.path,self.native),self.a)
        self.assertEqual(result["route"],"native")
        self.assertFalse(result["saved"])
        self.assertFalse(run(s,self.a)["saved"])

    def test_structural_alias_not_persisted_and_revocation_blocks_source(self):
        s=SatKnowledge(self.path,self.native)
        first=run(s,self.a)
        self.assertFalse(run(s,self.b)["saved"])
        s.revoke_formula(first["formula_sha256"])
        other=SatKnowledge(self.path,lambda task,conflicts:{"status":"SAT_VERIFIED","witness":[0,1,1]})
        self.assertEqual(run(other,self.b)["route"],"native")

    def test_revocation_during_matching(self):
        from unittest.mock import patch
        from strataloop.sat_encoding_match import discover_mapping
        s=SatKnowledge(self.path,self.native)
        first=run(s,self.a)
        def race(*args):
            result=discover_mapping(*args)
            s.revoke_formula(first["formula_sha256"])
            return result
        other=SatKnowledge(self.path,lambda task,conflicts:{"status":"SAT_VERIFIED","witness":[0,1,1]})
        with patch("strataloop.sat_knowledge.discover_mapping",side_effect=race):
            self.assertEqual(run(other,self.b)["route"],"native")

    def test_fresh_python_process_can_reuse(self):
        import subprocess,sys,json
        run(SatKnowledge(self.path,self.native),self.a)
        script=("import sys,json,hashlib; from strataloop.sat_knowledge import SatKnowledge; "
                "raw=bytes.fromhex(sys.argv[2]); "
                "s=SatKnowledge(sys.argv[1],solver=lambda *a,**k: (_ for _ in ()).throw(RuntimeError('unexpected native call'))); "
                "print(json.dumps(s.solve(raw,hashlib.sha256(raw).hexdigest())))")
        out=subprocess.check_output([sys.executable,"-c",script,str(self.path),self.b.hex()],timeout=15)
        self.assertEqual(json.loads(out)["route"],"structural")
