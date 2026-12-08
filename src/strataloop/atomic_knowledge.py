"""SQLite reference: serialize revocation and a database-local consumption record.

Not a remote actuator, authorization service, or distributed transaction.
Each operation owns a connection and a BEGIN IMMEDIATE transaction.
"""
import json
import sqlite3
from contextlib import contextmanager
from .scoped_sat import verify, digest, validate_formula


class KnowledgeStore:
    def __init__(self, path):
        self.path = str(path)
        with self.transaction() as db:
            db.execute("CREATE TABLE IF NOT EXISTS context (id INTEGER PRIMARY KEY CHECK(id=1), epoch INTEGER NOT NULL, payload TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS revoked (digest TEXT PRIMARY KEY)")
            db.execute("CREATE TABLE IF NOT EXISTS consumption (request_id TEXT PRIMARY KEY, epoch INTEGER NOT NULL, receipt TEXT NOT NULL)")

    @contextmanager
    def transaction(self):
        db = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        try:
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def initialize_sat_archive(self):
        """Separate data cache; no execution or consumption authority."""
        with self.transaction() as db:
            db.execute("CREATE TABLE IF NOT EXISTS sat_archive (identity TEXT PRIMARY KEY, n INTEGER NOT NULL, m INTEGER NOT NULL, payload TEXT NOT NULL)")
            db.execute("CREATE INDEX IF NOT EXISTS sat_archive_scope ON sat_archive(n,m,identity)")
            db.execute("CREATE TABLE IF NOT EXISTS sat_archive_revoked (identity TEXT PRIMARY KEY)")
            # Old databases may contain untracked structural aliases.
            # Invalidate old cache rows rather than guessing provenance.
            columns={r[1] for r in db.execute("PRAGMA table_info(sat_archive)")}
            if "fingerprint" not in columns:
                db.execute("ALTER TABLE sat_archive ADD COLUMN fingerprint TEXT")
                db.execute("DELETE FROM sat_archive")
            db.execute("CREATE INDEX IF NOT EXISTS sat_archive_fingerprint ON sat_archive(n,m,fingerprint,identity)")
            if "components" not in columns:
                db.execute("ALTER TABLE sat_archive ADD COLUMN components TEXT")
            db.execute("CREATE INDEX IF NOT EXISTS sat_archive_components ON sat_archive(n,m,fingerprint,components,identity)")
            db.execute("CREATE TABLE IF NOT EXISTS sat_archive_quarantine (identity TEXT PRIMARY KEY, payload_sha256 TEXT NOT NULL, reason TEXT NOT NULL)")
            if "last_used" not in columns:
                db.execute("ALTER TABLE sat_archive ADD COLUMN last_used INTEGER NOT NULL DEFAULT 0")
            db.execute("CREATE TABLE IF NOT EXISTS sat_archive_clock (id INTEGER PRIMARY KEY CHECK(id=1), tick INTEGER NOT NULL)")
            db.execute("INSERT OR IGNORE INTO sat_archive_clock VALUES(1,0)")
            db.execute("CREATE INDEX IF NOT EXISTS sat_archive_recency ON sat_archive(last_used,identity)")
            if "acquisition_ns" not in columns:
                db.execute("ALTER TABLE sat_archive ADD COLUMN acquisition_ns INTEGER NOT NULL DEFAULT 0")

    def set_context(self, *, n, base, assumptions):
        validate_formula(n, base)
        validate_formula(n, [assumptions])
        payload = json.dumps({"n": n, "base": base, "assumptions": assumptions}, sort_keys=True)
        with self.transaction() as db:
            db.execute("INSERT INTO context VALUES(1,1,?) ON CONFLICT(id) DO UPDATE SET epoch=epoch+1,payload=excluded.payload", (payload,))

    def revoke(self, receipt):
        with self.transaction() as db:
            cur = db.execute("INSERT OR IGNORE INTO revoked VALUES(?)", (digest(receipt),))
            if cur.rowcount:
                db.execute("UPDATE context SET epoch=epoch+1 WHERE id=1")

    def _check(self, db, receipt):
        row = db.execute("SELECT epoch,payload FROM context WHERE id=1").fetchone()
        if row is None:
            return {"decision": "missing_context"}
        epoch, payload = row
        revoked = {r[0] for r in db.execute("SELECT digest FROM revoked")}
        return {**verify(receipt, **json.loads(payload), revoked=revoked), "epoch": epoch}

    def inspect(self, receipt):
        with self.transaction() as db:
            return self._check(db, receipt)

    def consume(self, receipt, *, expected_epoch, request_id):
        """Atomically recheck and record a local effect; no external callback."""
        if type(expected_epoch) is not int or expected_epoch < 1 or not isinstance(request_id, str) or not request_id.strip():
            return {"decision": "invalid"}
        with self.transaction() as db:
            result = self._check(db, receipt)
            if result["decision"] != "valid_witness":
                return result
            if result["epoch"] != expected_epoch:
                return {"decision": "stale_epoch", "epoch": result["epoch"]}
            identity = result["receipt_sha256"]
            old = db.execute("SELECT epoch,receipt FROM consumption WHERE request_id=?", (request_id,)).fetchone()
            if old is not None:
                return {"decision": "already_consumed" if old == (expected_epoch, identity) else "request_conflict"}
            db.execute("INSERT INTO consumption VALUES(?,?,?)", (request_id, expected_epoch, identity))
            return {"decision": "consumed", "epoch": expected_epoch, "receipt_sha256": identity}

    def count(self):
        with self.transaction() as db:
            return db.execute("SELECT count(*) FROM consumption").fetchone()[0]
