# MySQL Test Results

## Current authoritative-schema status

The current schema authority is `sql/01_schema_ddl.sql`. Its required
`DocumentSequences`, generated receipt/refund numbers, masked views, 500-seat
trigger, and positive seat/ticket price constraints are documented in the
DDL. The supplied 100-seat AID seed and analytics queries are
`sql/02_data_seed_aid100.sql` and `sql/03_business_queries_aid100.sql`.

The current configured MySQL account was connected to
`concerthub_test_squad18` on MySQL 8.0.46. Inspection showed that database is
an older schema variant: `DocumentSequences` is missing there, although it is
present in the authoritative DDL. This is a test-database mismatch, not an
omission in the current schema. An attempt to create the separately named
`concerthub_lab3_test` database was denied with MySQL error 1044. No DDL or
seed changes were applied to the existing database.
Consequently, migration, seed, analytics comparison, and live acceptance
against the authoritative DDL are **not verified**.

| Validation | Result |
|---|---|
| Local unit suite | 21 tests passed |
| Python compilation | Passed |
| `git diff --check` | Passed |
| Connection to configured MySQL | Connected to MySQL 8.0.46; confirmed the current database is the older `concerthub_test_squad18` schema |
| Authoritative DDL migration | Blocked: app account cannot create `concerthub_lab3_test` (error 1044) |
| AID 100-seat seed | Not run |
| Six supplied business queries | Not run |
| Latest-schema MySQL acceptance | Pending isolated database provisioning |

## Historical acceptance run — older schema

The following is retained as historical evidence only. On 2026-12-12, a
previous acceptance run reported 16 passing tests against
`concerthub_test_squad18`, which did not contain `DocumentSequences` and is
not the current authoritative-schema test target. Those results do not prove
the current DDL or AID package has passed live MySQL testing.

That older run covered connectivity and views, service CRUD, staff roles,
reservation locking, mock payment and ticket paths, gate scans, analytics,
and Streamlit portal rendering. The exact foreign-key error codes returned by
that server were 1217/1216 rather than the specifically requested 1451/1452.
This historical difference must not be reported as a verified latest-schema
acceptance result.

## Required next steps

1. Have a DBA provision a separate empty MySQL 8 test database and grant the
   migration operator the necessary privileges.
2. Verify the target host, port, and database before running any destructive
   DDL or seed.
3. Apply the authoritative DDL and AID seed only in that isolated database.
4. Run all six business queries and compare their output with the AID report.
5. Run live acceptance checks for payment, ticket/PDF issuance, refund policy
   and `LATE_PAYMENT`, delivery retries, gate validation, role checks,
   500-seat enforcement, and atomic two-seat concurrency.

Never run the authoritative DDL or the fixed AID seed against a populated or
shared database. The source DDL begins with `DROP DATABASE`; the AID seed is
synthetic and not idempotent.
