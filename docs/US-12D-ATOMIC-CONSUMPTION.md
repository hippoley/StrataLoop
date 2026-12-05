# US-12D local atomic consumption reference

SQLite BEGIN IMMEDIATE serializes consumer-owned context changes, revocation
and database-local consumption records across connections to one database.
Inspection is advisory. Consumption rechecks current scope and revocation
and rejects stale epochs. A request ID prevents duplicate local records
within the same epoch and receipt. Revocation after a committed consumption
cannot undo it. Retry after revocation reports current invalidity, not
historical success. A local record is not an external actuator effect.
No remote callbacks, distributed consistency, authenticated producers,
tenant isolation, or atomic AMC integration are claimed.

AMC main tree c3f8a3404447419f6940bf155146edc7157bc540 contains
docs/OUTBOX-CONSUMER.md, which specifies database-local handlers in the
same PostgreSQL transaction, at-least-once delivery, and no remote HTTP
inside the transaction. This reference follows that boundary, not a new
distributed transaction protocol. Actual AMC adapter remains open.

Run python -m unittest discover -s tests -p test_atomic_knowledge.py -v.
Five tests cover stale context, revocation between inspection/use, concurrent
duplicate consumption, competing revocation, and rollback injection.
