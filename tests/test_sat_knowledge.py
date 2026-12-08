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


    def test_fingerprint_filters_same_dimension_noise(self):
        from strataloop.sat_encoding_match import structural_fingerprint
        from strataloop.external_dimacs import parse
        from strataloop.scoped_sat import digest
        import json
        s=SatKnowledge(self.path,self.native)
        first=run(s,self.a)
        # Distinct valid SAT formulas of identical n and m; all have
        # positive-only clauses, unlike the source's negative literals.
        import itertools
        distractors=list(itertools.product((1,2,3),repeat=3))
        with s.store.transaction() as db:
            for triple in distractors:
                clauses=[[v] for v in triple]
                key=digest({"n":3,"clauses":clauses})
                payload=json.dumps({"n":3,"clauses":clauses,"witness":[1,1,1]})
                db.execute("INSERT INTO sat_archive(identity,n,m,payload,fingerprint) VALUES(?,?,?,?,?)",
                           (key,3,3,payload,structural_fingerprint(3,clauses)))
        r=run(SatKnowledge(self.path,self.forbidden),self.b)
        self.assertEqual(r["route"],"structural")
        self.assertEqual(r["candidates_checked"],1)

    def test_fingerprint_invariant_and_not_proof(self):
        from strataloop.sat_encoding_match import structural_fingerprint
        from strataloop.external_dimacs import parse
        a=parse(self.a,hashlib.sha256(self.a).hexdigest())
        b=parse(self.b,hashlib.sha256(self.b).hexdigest())
        self.assertEqual(structural_fingerprint(3,a["clauses"]),structural_fingerprint(3,b["clauses"]))
        self.assertNotEqual(structural_fingerprint(3,a["clauses"]),structural_fingerprint(3,[[1],[2],[3]]))

    def test_old_archive_invalidated_but_tombstones_preserved(self):
        import sqlite3
        from strataloop.scoped_sat import digest
        key=digest({"n":3,"clauses":[[1,-2],[2,3],[-3]]})
        with sqlite3.connect(self.path) as db:
            db.execute("CREATE TABLE sat_archive(identity TEXT PRIMARY KEY,n INTEGER,m INTEGER,payload TEXT)")
            db.execute("CREATE TABLE sat_archive_revoked(identity TEXT PRIMARY KEY)")
            db.execute("INSERT INTO sat_archive VALUES(?,?,?,?)",(key,3,3,"{}"))
            db.execute("INSERT INTO sat_archive_revoked VALUES(?)",(key,))
        s=SatKnowledge(self.path,self.native)
        with s.store.transaction() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM sat_archive").fetchone()[0],0)
        r=run(s,self.a)
        self.assertEqual(r["route"],"native")
        self.assertFalse(r["saved"])


    def test_experimental_refinement_recovers_sqlite_rank(self):
        import json
        from strataloop.sat_recall_frontier import cohort
        from strataloop.sat_encoding_match import structural_fingerprint,component_sizes
        from strataloop.scoped_sat import digest
        archive,targets=cohort(256,89101)
        source=archive[-1]
        key=lambda a:digest({"n":a["n"],"clauses":a["clauses"]})
        # Actual SQL order, not insertion order. Generate sufficient lower
        # digest distractors by choosing a high-digest equivalent source.
        from strataloop.sat_encoding_economics import reencode
        source=max((reencode(source,i)[0] for i in range(64)),key=key)
        noise=sorted((a for a in archive[:-1] if key(a)<key(source)),key=key)
        self.assertGreaterEqual(len(noise),8)
        s=SatKnowledge(self.path,self.forbidden,refine=True)
        with s.store.transaction() as db:
            for a in noise+[source]:
                n,c=a["n"],a["clauses"]
                db.execute("INSERT INTO sat_archive(identity,n,m,payload,fingerprint,components) VALUES(?,?,?,?,?,?)",
                           (key(a),n,len(c),json.dumps({"n":n,"clauses":c,"witness":[1]*n}),
                            structural_fingerprint(n,c),json.dumps(component_sizes(n,c),separators=(",",":"))))
        data=raw(targets[0]["clauses"],targets[0]["n"])
        baseline=SatKnowledge(self.path,lambda task,conflicts:{"status":"UNRESOLVED","witness":None})
        self.assertEqual(run(baseline,data)["status"],"UNRESOLVED")
        result=run(s,data)
        self.assertEqual(result["route"],"structural")
        self.assertTrue(result["refined"])
        self.assertEqual(result["candidates_checked"],1)
        s.revoke_formula(key(source))
        fallback=SatKnowledge(self.path,lambda task,conflicts:{"status":"SAT_VERIFIED","witness":[1]*task["n"]},refine=True)
        self.assertEqual(run(fallback,data)["route"],"native")

    def test_refined_native_write_stores_component_signature(self):
        s=SatKnowledge(self.path,self.native,refine=True)
        first=run(s,self.a)
        self.assertTrue(first["saved"])
        with s.store.transaction() as db:
            self.assertEqual(db.execute("SELECT components FROM sat_archive").fetchone()[0],"[3]")


    def test_backfill_validates_and_preserves_revocation(self):
        s=SatKnowledge(self.path,self.native)
        first=run(s,self.a)
        s.solver=self.forbidden
        r=s.backfill_components(1)
        self.assertEqual((r["examined"],r["updated"],r["invalid"]),(1,1,0))
        self.assertEqual(s.backfill_components()["examined"],0)
        s.revoke_formula(first["formula_sha256"])
        self.assertEqual(s.backfill_components()["updated"],0)
        with s.store.transaction() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM sat_archive_revoked").fetchone()[0],1)

    def test_backfill_rejects_corrupt_payload(self):
        s=SatKnowledge(self.path,self.native)
        run(s,self.a)
        with s.store.transaction() as db:
            db.execute("UPDATE sat_archive SET payload='{}'")
        r=s.backfill_components()
        self.assertEqual((r["updated"],r["invalid"]),(0,1))

    def test_backfill_revocation_race(self):
        from unittest.mock import patch
        from strataloop.sat_encoding_match import component_sizes
        s=SatKnowledge(self.path,self.native)
        first=run(s,self.a)
        def race(*args):
            out=component_sizes(*args)
            s.revoke_formula(first["formula_sha256"])
            return out
        with patch("strataloop.sat_knowledge.component_sizes",side_effect=race):
            r=s.backfill_components()
        self.assertEqual((r["updated"],r["stale"]),(0,1))


    def test_quarantine_does_not_starve_backfill(self):
        s=SatKnowledge(self.path,self.native)
        first=run(s,self.a)
        run(SatKnowledge(self.path,lambda task,conflicts:{"status":"SAT_VERIFIED","witness":[1,0]}),raw([[1]],2))
        with s.store.transaction() as db:
            bad=db.execute("SELECT identity FROM sat_archive ORDER BY identity LIMIT 1").fetchone()[0]
            db.execute("UPDATE sat_archive SET payload='{}' WHERE identity=?",(bad,))
        s.solver=self.forbidden
        r=s.backfill_components(1)
        self.assertEqual((r["invalid"],r["quarantined"]),(1,1))
        self.assertEqual(s.backfill_components(1)["updated"],1)
        self.assertEqual(s.backfill_components(1)["examined"],0)
        with s.store.transaction() as db:
            self.assertEqual(db.execute("SELECT identity,payload_sha256 FROM sat_archive_quarantine").fetchone(),(bad,hashlib.sha256(b"{}").hexdigest()))

    def test_native_repair_clears_quarantine(self):
        s=SatKnowledge(self.path,self.native)
        first=run(s,self.a)
        with s.store.transaction() as db:
            db.execute("UPDATE sat_archive SET payload='{}'")
        self.assertEqual(s.backfill_components()["quarantined"],1)
        self.assertEqual(run(s,self.a)["route"],"native")
        with s.store.transaction() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM sat_archive_quarantine").fetchone()[0],0)

    def test_quarantine_cannot_delete_concurrent_repair(self):
        from unittest.mock import patch
        from strataloop.external_dimacs import verify
        s=SatKnowledge(self.path,self.native)
        run(s,self.a)
        with s.store.transaction() as db:
            good=db.execute("SELECT payload FROM sat_archive").fetchone()[0]
            db.execute("UPDATE sat_archive SET payload='{}'")
        import strataloop.sat_knowledge as module
        original=module.json.loads
        def repair(payload):
            with s.store.transaction() as db:
                db.execute("UPDATE sat_archive SET payload=?",(good,))
            return original(payload)
        with patch("strataloop.sat_knowledge.json.loads",side_effect=repair):
            r=s.backfill_components()
        self.assertEqual((r["quarantined"],r["stale"]),(0,1))
        self.assertEqual(s.backfill_components()["updated"],1)


    def test_lru_preserves_recently_reused_source_across_reopen(self):
        def native(task,conflicts):
            return {"status":"SAT_VERIFIED","witness":[1]*task["n"]}
        items=[raw([[1]],n) for n in (2,3,4)]
        s=SatKnowledge(self.path,native,eviction="lru",capacity=2)
        first=run(s,items[0])["formula_sha256"]
        second=run(s,items[1])["formula_sha256"]
        s=SatKnowledge(self.path,native,eviction="lru",capacity=2)
        self.assertEqual(run(s,items[0])["route"],"exact")
        third=run(s,items[2])["formula_sha256"]
        with s.store.transaction() as db:
            ids={r[0] for r in db.execute("SELECT identity FROM sat_archive")}
        self.assertEqual(ids,{first,third})
        self.assertNotIn(second,ids)

    def test_lru_structural_hit_touches_source_not_alias(self):
        s=SatKnowledge(self.path,self.native,eviction="lru",capacity=2)
        first=run(s,self.a)["formula_sha256"]
        with s.store.transaction() as db:
            old=db.execute("SELECT last_used FROM sat_archive").fetchone()[0]
        self.assertEqual(run(s,self.b)["route"],"structural")
        with s.store.transaction() as db:
            rows=db.execute("SELECT identity,last_used FROM sat_archive").fetchall()
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0][0],first)
        self.assertGreater(rows[0][1],old)

    def test_eviction_policy_validation(self):
        for kwargs in ({"capacity":0},{"capacity":True},{"eviction":"unknown"}):
            with self.assertRaises(ValueError):
                SatKnowledge(self.path,**kwargs)


    def test_cost_admission_can_reject_new_cheap_entry(self):
        def native(task,conflicts):
            return {"status":"SAT_VERIFIED","witness":[1]*task["n"]}
        s=SatKnowledge(self.path,native,eviction="cost",capacity=1)
        # Set a controlled historical cost to isolate the admission rule.
        a=raw([[1]],2)
        b=raw([[1]],3)
        first=run(s,a)
        with s.store.transaction() as db:
            db.execute("UPDATE sat_archive SET acquisition_ns=? WHERE identity=?",(10**12,first["formula_sha256"]))
        r=run(s,b)
        self.assertEqual(r["route"],"native")
        self.assertFalse(r["saved"])
        self.assertEqual(run(s,a)["route"],"exact")
        with s.store.transaction() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM sat_archive").fetchone()[0],1)

    def test_cost_policy_records_measured_acquisition(self):
        s=SatKnowledge(self.path,self.native,eviction="cost",capacity=2)
        result=run(s,self.a)
        with s.store.transaction() as db:
            self.assertEqual(db.execute("SELECT acquisition_ns FROM sat_archive").fetchone()[0],min(result["solver_ns"],10**12))


    def test_admission_gate_skips_persistence_but_returns_verified_answer(self):
        s=SatKnowledge(self.path,self.native,min_acquisition_ns=10**12)
        r=run(s,self.a)
        self.assertEqual(r["status"],"SAT_VERIFIED")
        self.assertTrue(r["admission_skipped"])
        self.assertFalse(r["saved"])
        with s.store.transaction() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM sat_archive").fetchone()[0],0)

    def test_admission_gate_keeps_default_and_validates_threshold(self):
        s=SatKnowledge(self.path,self.native)
        self.assertFalse(run(s,self.a)["admission_skipped"])
        for value in (-1,True,1.5,10**12+1):
            with self.assertRaises(ValueError):
                SatKnowledge(self.path,min_acquisition_ns=value)


    def test_positive_direct_path_skips_lookup_and_solver(self):
        s=SatKnowledge(self.path,self.forbidden,positive_fast_path=True)
        r=run(s,raw([[1],[2]],3))
        self.assertEqual(r["route"],"direct_positive")
        self.assertEqual(r["witness"],[1,1,1])
        self.assertEqual(r["lookup_ns"],0)
        self.assertFalse(r["saved"])
        self.assertFalse(r["execution_authorized"])

    def test_positive_path_rejects_empty_clause_and_mixed_sign(self):
        s=SatKnowledge(self.path,lambda task,conflicts:{"status":"UNRESOLVED","witness":None},positive_fast_path=True)
        for clauses in ([[]],[[1,-2]]):
            self.assertEqual(run(s,raw(clauses))["route"],"native")
