"""Persistent SAT witness reuse, with bounded retrieval and native fallback.

Local SQLite data cache; not an authorization service. Every returned
witness is checked against the current formula. No UNSAT caching.
"""
import json
import hashlib
import re
from time import perf_counter_ns
from .atomic_knowledge import KnowledgeStore
from .external_dimacs import parse,solve,verify,MAX_BYTES
from .scoped_sat import digest,validate_formula,transfer_encoding_witness
from .sat_encoding_match import discover_mapping,structural_fingerprint,component_sizes

MAX_ENTRIES=256
MAX_PAYLOAD=1024*1024
MAX_CANDIDATES=8

class SatKnowledge:
    def __init__(self,path,solver=solve,refine=False,eviction="digest",capacity=MAX_ENTRIES,min_acquisition_ns=0,positive_fast_path=False):
        if eviction not in ("digest","lru","cost") or type(capacity) is not int or not 1<=capacity<=MAX_ENTRIES:
            raise ValueError("archive policy")
        if type(min_acquisition_ns) is not int or not 0<=min_acquisition_ns<=10**12:
            raise ValueError("minimum acquisition cost")
        if type(positive_fast_path) is not bool:
            raise ValueError("positive fast path")
        self.positive_fast_path=positive_fast_path
        self.min_acquisition_ns=min_acquisition_ns
        self.eviction=eviction
        self.capacity=capacity
        if type(refine) is not bool:
            raise ValueError("refine")
        self.refine=refine
        self.store=KnowledgeStore(path)
        self.store.initialize_sat_archive()
        self.solver=solver

    @staticmethod
    def _touch(db,identity):
        # A transaction-local logical sequence avoids clock skew between processes.
        db.execute("UPDATE sat_archive_clock SET tick=tick+1 WHERE id=1")
        db.execute("UPDATE sat_archive SET last_used=(SELECT tick FROM sat_archive_clock WHERE id=1) WHERE identity=?",(identity,))

    def revoke_formula(self,identity):
        """Permanently exclude this exact formula identity from local reuse.

        This is not scoped-SAT receipt revocation or a semantic class ban.
        Native solving remains available, but the tombstone blocks caching.
        """
        if type(identity) is not str or re.fullmatch(r"[0-9a-f]{64}",identity) is None:
            raise ValueError("formula identity")
        with self.store.transaction() as db:
            db.execute("INSERT OR IGNORE INTO sat_archive_revoked VALUES(?)",(identity,))
            db.execute("DELETE FROM sat_archive WHERE identity=?",(identity,))

    def backfill_components(self,limit=16):
        """Explicit bounded maintenance; never invoke a solver.
        Verify archived content before indexing; recheck under write lock.
        """
        if type(limit) is not int or not 1<=limit<=MAX_ENTRIES:
            raise ValueError("backfill limit")
        start=perf_counter_ns()
        with self.store.transaction() as db:
            rows=db.execute("SELECT identity,n,m,payload,fingerprint FROM sat_archive WHERE components IS NULL AND length(CAST(payload AS BLOB))<=? AND identity NOT IN (SELECT identity FROM sat_archive_revoked) ORDER BY identity LIMIT ?",(MAX_PAYLOAD,limit)).fetchall()
        updated=invalid=stale=quarantined=0
        for identity,n,m,payload,fingerprint in rows:
            try:
                entry=json.loads(payload)
                if type(entry) is not dict or set(entry)!={"n","clauses","witness"}:
                    raise ValueError("archive entry")
                clauses=entry["clauses"]
                validate_formula(entry["n"],clauses)
                if entry["n"]!=n or len(clauses)!=m or digest({"n":n,"clauses":clauses})!=identity or not verify(entry,entry["witness"]) or structural_fingerprint(n,clauses)!=fingerprint:
                    raise ValueError("archive identity or witness")
                signature=json.dumps(component_sizes(n,clauses),separators=(",",":"))
            except (ValueError,TypeError,KeyError,RecursionError,OverflowError):
                invalid+=1
                # Compare the entire observed row before removing it. A
                # concurrent repair or revocation must not be overwritten.
                with self.store.transaction() as db:
                    cur=db.execute("DELETE FROM sat_archive WHERE identity=? AND n=? AND m=? AND payload=? AND fingerprint IS ? AND components IS NULL AND identity NOT IN (SELECT identity FROM sat_archive_revoked)",(identity,n,m,payload,fingerprint))
                    if cur.rowcount:
                        raw=payload.encode("utf-8") if isinstance(payload,str) else bytes(payload)
                        db.execute("INSERT OR REPLACE INTO sat_archive_quarantine VALUES(?,?,?)",(identity,hashlib.sha256(raw).hexdigest(),"invalid_archive_entry"))
                        db.execute("DELETE FROM sat_archive_quarantine WHERE identity IN (SELECT identity FROM sat_archive_quarantine WHERE identity<>? ORDER BY identity LIMIT MAX(0,(SELECT count(*) FROM sat_archive_quarantine)-?))",(identity,MAX_ENTRIES))
                        quarantined+=1
                    else:
                        stale+=1
                continue
            with self.store.transaction() as db:
                cur=db.execute("UPDATE sat_archive SET components=? WHERE identity=? AND n=? AND m=? AND payload=? AND fingerprint=? AND components IS NULL AND identity NOT IN (SELECT identity FROM sat_archive_revoked)",(signature,identity,n,m,payload,fingerprint))
                updated+=cur.rowcount
                stale+=1-cur.rowcount
        return {"examined":len(rows),"updated":updated,"invalid":invalid,"stale":stale,"quarantined":quarantined,
                "elapsed_ns":perf_counter_ns()-start,"execution_authorized":False}

    def solve(self,raw,expected_sha256,conflicts=20000):
        if type(conflicts) is not int or not 1<=conflicts<=1000000:
            raise ValueError("conflict budget")
        start=perf_counter_ns()
        task=parse(raw,expected_sha256)
        n,clauses=task["n"],task["clauses"]
        # A sufficient, directly checkable certificate, not a learned
        # hardness prediction. Empty clauses must fail the condition.
        if self.positive_fast_path and all(c and all(lit>0 for lit in c) for c in clauses):
            witness=[1]*n
            if not verify(task,witness):
                raise ValueError("invalid direct certificate")
            return {"schema":"strataloop.sat-knowledge.v1","status":"SAT_VERIFIED","witness":witness,
                    "formula_sha256":digest({"n":n,"clauses":clauses}),"input_sha256":expected_sha256,
                    "route":"direct_positive","structural_fingerprint":None,"candidates_checked":0,
                    "candidate_truncated":False,"eviction":self.eviction,"capacity":self.capacity,
                    "refined":False,"invalid_entries":0,"saved":False,"admission_skipped":True,
                    "min_acquisition_ns":self.min_acquisition_ns,"lookup_ns":0,"solver_ns":0,"save_ns":0,
                    "elapsed_ns":perf_counter_ns()-start,"solver_stats":None,
                    "execution_authorized":False,"rsi_verified":False}
        identity=digest({"n":n,"clauses":clauses})
        fingerprint=structural_fingerprint(n,clauses)
        witness=None
        route="native"
        attempts=0
        invalid=0
        lookup_start=perf_counter_ns()
        refined=False
        with self.store.transaction() as db:
            rows=db.execute("SELECT identity,payload FROM sat_archive WHERE n=? AND m=? AND fingerprint=? AND length(CAST(payload AS BLOB))<=? AND identity NOT IN (SELECT identity FROM sat_archive_revoked) AND NOT EXISTS (SELECT 1 FROM sat_archive_revoked WHERE identity=?) ORDER BY (identity=?) DESC,identity LIMIT ?",
                            (n,len(clauses),fingerprint,MAX_PAYLOAD,identity,identity,MAX_CANDIDATES+1)).fetchall()
        if self.refine and len(rows)>MAX_CANDIDATES and rows[0][0]!=identity:
            signature=json.dumps(component_sizes(n,clauses),separators=(",",":"))
            # NULL represents older/unindexed rows. Do not silently exclude them.
            with self.store.transaction() as db:
                rows=db.execute("SELECT identity,payload FROM sat_archive WHERE n=? AND m=? AND fingerprint=? AND (components=? OR components IS NULL OR identity=?) AND length(CAST(payload AS BLOB))<=? AND identity NOT IN (SELECT identity FROM sat_archive_revoked) AND NOT EXISTS (SELECT 1 FROM sat_archive_revoked WHERE identity=?) ORDER BY (identity=?) DESC,identity LIMIT ?",
                                (n,len(clauses),fingerprint,signature,identity,MAX_PAYLOAD,identity,identity,MAX_CANDIDATES+1)).fetchall()
            refined=True
        truncated=len(rows)>MAX_CANDIDATES
        rows=rows[:MAX_CANDIDATES]
        for key,payload in rows:
            attempts+=1
            try:
                entry=json.loads(payload)
                if type(entry) is not dict or set(entry)!={"n","clauses","witness"}:
                    raise ValueError("archive entry")
                old={"n":entry["n"],"clauses":entry["clauses"]}
                validate_formula(old["n"],old["clauses"])
                if old["n"]!=n or len(old["clauses"])!=len(clauses) or digest(old)!=key or not verify(old,entry["witness"]):
                    raise ValueError("archive identity or witness")
                if key==identity:
                    candidate=entry["witness"]
                    kind="exact"
                else:
                    found=discover_mapping(n,old["clauses"],clauses)
                    if found["status"]!="EQUIVALENT_ENCODING":
                        continue
                    candidate=transfer_encoding_witness(n,old["clauses"],clauses,found["mapping"],entry["witness"])["witness"]
                    kind="structural"
                if verify(task,candidate):
                    # Linearize the local reuse decision against revocation
                    # and replacement after expensive matching outside the lock.
                    with self.store.transaction() as db:
                        live=db.execute("SELECT payload FROM sat_archive WHERE identity=? AND identity NOT IN (SELECT identity FROM sat_archive_revoked) AND NOT EXISTS (SELECT 1 FROM sat_archive_revoked WHERE identity=?)",
                                        (key,identity)).fetchone()
                        if live is None or live[0]!=payload:
                            continue
                        if self.eviction in ("lru","cost"):
                            self._touch(db,key)
                        witness,route=candidate,kind
                    break
                raise ValueError("target witness")
            except (ValueError,TypeError,KeyError,RecursionError,OverflowError):
                invalid+=1
        lookup_ns=perf_counter_ns()-lookup_start
        solver_ns=0
        stats=None
        if witness is None:
            s=perf_counter_ns()
            result=self.solver(task,conflicts=conflicts)
            solver_ns=perf_counter_ns()-s
            status,witness=result["status"],result["witness"]
            stats=result.get("solver_stats")
        else:
            status="SAT_VERIFIED"
        if status not in ("SAT_VERIFIED","UNRESOLVED","UNSAT_UNVERIFIED"):
            raise ValueError("solver status")
        if status=="SAT_VERIFIED":
            if not verify(task,witness):
                raise ValueError("invalid target witness")
        elif witness is not None:
            raise ValueError("unexpected witness")
        save_start=perf_counter_ns()
        saved=False
        # Do not materialize derived aliases: a revoked source must not
        # silently survive as a newly cached structural copy.
        admission_skipped=status=="SAT_VERIFIED" and route=="native" and solver_ns<self.min_acquisition_ns
        if status=="SAT_VERIFIED" and route=="native" and not admission_skipped:
            payload=json.dumps({"n":n,"clauses":clauses,"witness":witness},separators=(",",":"),allow_nan=False)
            if len(payload.encode("utf-8"))<=MAX_PAYLOAD:
                signature=json.dumps(component_sizes(n,clauses),separators=(",",":")) if self.refine else None
                with self.store.transaction() as db:
                    cur=db.execute("INSERT OR REPLACE INTO sat_archive(identity,n,m,payload,fingerprint,components) SELECT ?,?,?,?,?,? WHERE NOT EXISTS (SELECT 1 FROM sat_archive_revoked WHERE identity=?)",(identity,n,len(clauses),payload,fingerprint,signature,identity))
                    saved=cur.rowcount==1
                    if saved:
                        db.execute("DELETE FROM sat_archive_quarantine WHERE identity=?",(identity,))
                        if self.eviction=="cost":
                            # Measured acquisition cost is only a proxy for
                            # future savings, not a verified counterfactual.
                            # Allow rejecting the new item itself.
                            db.execute("UPDATE sat_archive SET acquisition_ns=? WHERE identity=?",(min(solver_ns,10**12),identity))
                            self._touch(db,identity)
                            db.execute("DELETE FROM sat_archive WHERE identity IN (SELECT identity FROM sat_archive ORDER BY acquisition_ns,last_used,identity LIMIT MAX(0,(SELECT count(*) FROM sat_archive)-?))",(self.capacity,))
                            saved=db.execute("SELECT 1 FROM sat_archive WHERE identity=?",(identity,)).fetchone() is not None
                        elif self.eviction=="lru":
                            self._touch(db,identity)
                            db.execute("DELETE FROM sat_archive WHERE identity IN (SELECT identity FROM sat_archive WHERE identity<>? ORDER BY last_used,identity LIMIT MAX(0,(SELECT count(*) FROM sat_archive)-?))",(identity,self.capacity))
                        else:
                            db.execute("DELETE FROM sat_archive WHERE identity IN (SELECT identity FROM sat_archive WHERE identity<>? ORDER BY identity LIMIT MAX(0,(SELECT count(*) FROM sat_archive)-?))",(identity,self.capacity))
        return {"schema":"strataloop.sat-knowledge.v1","status":status,"witness":witness,
                "formula_sha256":identity,"input_sha256":expected_sha256,"route":route,
                "structural_fingerprint":fingerprint,"candidates_checked":attempts,"candidate_truncated":truncated,"eviction":self.eviction,"capacity":self.capacity,"refined":refined,"invalid_entries":invalid,"saved":saved,"admission_skipped":admission_skipped,"min_acquisition_ns":self.min_acquisition_ns,
                "lookup_ns":lookup_ns,"solver_ns":solver_ns,"save_ns":perf_counter_ns()-save_start,
                "elapsed_ns":perf_counter_ns()-start,"solver_stats":stats,
                "execution_authorized":False,"rsi_verified":False}

if __name__=="__main__":
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("cnf",type=Path)
    p.add_argument("--sha256",required=True)
    p.add_argument("--db",required=True,type=Path)
    p.add_argument("--conflicts",type=int,default=20000)
    p.add_argument("--refine",action="store_true",help="experimental component-index refinement")
    a=p.parse_args()
    with a.cnf.open("rb") as f:
        print(json.dumps(SatKnowledge(a.db,refine=a.refine).solve(f.read(MAX_BYTES+1),a.sha256,a.conflicts),sort_keys=True,allow_nan=False))
