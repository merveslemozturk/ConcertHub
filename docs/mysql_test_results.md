# MySQL Test Results — Isolated MySQL 8 Acceptance Run

**Recorded:** 2026-12-08  
**Test server:** MySQL 8.0.46, `127.0.0.1:3307`, schema `concerthub_test_squad18`  
**Scope:** MySQL installation, isolated schema DDL, and live acceptance tests.  
**Safety:** Existing MySQL 9.7 on port 3306 and its data directory were left running and untouched.

## Environment observations

| Check | Actual observation | Result |
|---|---|---|
| Python | `Python 3.13.7` | Detected |
| MySQL CLI | `mysql Ver 9.7.1 for macos26.6 on arm64 (Homebrew)` | Installed; not MySQL 8 |
| Homebrew server formula | `mysql 9.7.1_1` | Installed |
| MySQL 8 server | `8.0.46` | Installed separately and verified |
| MySQL daemon process | PID `1567`; executable `/opt/homebrew/opt/mysql/bin/mysqld`; arguments include `--datadir=/opt/homebrew/var/mysql` | Process was running during inspection |
| Existing MySQL listener | `127.0.0.1:3306` | Still listening; not modified |
| Isolated test MySQL | `SELECT VERSION(), @@port, @@datadir, @@bind_address, @@event_scheduler` returned `8.0.46`, `3307`, `/Users/eslemozturk/Library/Application Support/ConcertHub/mysql8-test-data/`, `127.0.0.1`, `ON` | Verified live |
| MySQL launch service | `brew services list` showed `mysql started`; launch agent `sh.brew.mysql.plist`, `KeepAlive=true` | Service registered |
| MySQL data directory | `/opt/homebrew/var/mysql` exists | Existing data preserved; not opened or modified |
| Server binary self-report | `mysqld --version` aborted because `libabsl_base.2605.0.0.dylib` could not be loaded from the installed Homebrew dependency paths | Current installed server binary is not runnable in this shell state |
| Authentication probe | Passwordless `root` socket/TCP probes were denied; the separate app-account connection below succeeded | Expected for protected root account; test schema access verified separately |
| MySQL Workbench | `/Applications/MySQL Workbench.app`, version `26.10.0` | Installed |
| Test schema DDL | Executed only `sql/01_schema_ddl_test.sql`; it targets `concerthub_test_squad18` and contains no executable `DROP DATABASE` | Completed; source DDL unchanged |
| Created objects | 10 base tables, 4 views, 22 triggers; `sp_expire_stale_orders`; `ev_expire_stale_orders` ENABLED | Verified with MySQL metadata |
| Test app connection | App account returned `('8.0.46', 'concerthub_test_squad18', 3307)` | Verified |
| App account privileges | SELECT/INSERT/UPDATE/DELETE on the test schema; EXECUTE only on the expiry procedure | Created for the isolated test instance |
| Local credentials | Project `.env` and external `mysql8-admin.env`, file mode `0600`; project `.env` is ignored by Git | Passwords were not printed or committed |
| Seed/query handoff files | `02_data_seed.sql` and `03_business_queries.sql` missing | Waiting on team |

## Live acceptance results

The latest full acceptance run, completed after the arena redesign, executed
all 13 methods in `tests/mysql_acceptance.py`; the suite reported **13 passed,
0 failed, 0 skipped** on 2026-12-08 at 21:09 local time. A separate row records
the exact MySQL FK errno pair this server did not emit. Overall suite success
does not turn that unobserved exact-code requirement into a pass.

| Test | Expected result | Actual result on MySQL 8.0.46 | Status |
|---|---|---|---|
| 01 — Connectivity and views | Connect to the test schema; find required tables/views; read seat, sales and refund views | Connected using the limited app account; schema checks and live view reads succeeded | PASS |
| 02 — Service CRUD and staff lifecycle | Create/read/update/delete an empty concert; update a seat price; create, deactivate and reject inactive staff login | All operations completed against the test schema; the empty concert was removed; financial/scan records were not touched | PASS |
| 03 — Duplicate, FK, CHECK and trigger errors | Receive 1062, 1451/1452, 3819 and 1644 from actual invalid operations | Server emitted 1062, 1217 (FK delete restriction), 1216 (FK reference), 3819 and 1644; each operation rolled back | PASS for tested operation/error-family paths |
| 03a — Exact FK errno requirement | Observe exact MySQL errors 1451 and 1452 | This MySQL/InnoDB instance emitted 1217 and 1216 instead. Application message mapping includes both errno variants, but 1451/1452 were not observed live | FAIL — exact codes not verified |
| 04 — Atomic and concurrent reservation | Reject an unavailable seat without holding any other group seat; only one concurrent same-seat reservation wins | Conflicting group left the remaining seat available; concurrent requests produced one reservation and one rejection | PASS |
| 05 — Failed payment and timeout | Failed/expired orders release their held seats | Training payment failure released the seat; `sp_expire_stale_orders()` expired the stale order and released its seat | PASS |
| 06 — Ticket, gate, refund, delivery and analytics | Issue only after successful payment; record gate attempts; reject repeat use; apply refund; query live views; keep delivery pending | Paid order created a ticket; early/wrong-concert/valid/duplicate scans were classified and logged; refund and view totals matched; delivery stayed pending | PASS |
| 07 — Refund tiers | Apply the configured 50% and 0% eligibility thresholds and reject an ineligible refund | Live eligibility view returned 50% and 0%; the eligible refund amount was recorded and the ineligible request rejected. The 100% case was also checked in test 06 | PASS |
| 08 — Service authorization | Reject an unauthorized role and authenticate an active staff account | FINANCE-only analytics and ADMIN-only operation checks rejected the GATE_STAFF actor; bcrypt-backed test login succeeded | PASS |
| 09 — Customer discovery filter | Exclude `Acceptance ` fixtures while showing explicitly labelled demo concerts | Public discovery query excluded acceptance fixtures and included `[DEMO]` concerts | PASS |
| 10 — Role portal rendering | Render ADMIN, FINANCE and GATE_STAFF portals; show Database Diagnostics only to ADMIN | All three AppTest portal renders completed without exceptions; diagnostics appeared only for ADMIN | PASS |
| 11 — Admin UI CRUD | Admin forms must write/read/update/delete a test-only empty concert in MySQL | UI-created concert was read from MySQL, updated through the form, then deleted; final row was absent | PASS |
| 12 — Finance refresh | Dashboard refresh must reflect a changed live view value | Deactivating one available demo seat changed the Available Seats KPI by exactly one on refresh; the seat was reactivated in `finally` | PASS |
| 13 — Arena UI selection | Render configured MySQL blocks/seats; preserve cross-block selection; toggle seats; enforce the six-ticket limit without creating an order | AppTest selected six real seats across VIP and Orchestra, rejected the seventh, toggled one selection off, confirmed summary fields, verified seats remained AVAILABLE, and confirmed Orders count did not change | PASS |

### Supporting checks and current dashboard observation

| Check | Expected result | Actual result | Status |
|---|---|---|---|
| Local unit tests | All focused unit tests pass | `Ran 8 tests ... OK` after the arena change | PASS |
| Python compilation | App and test modules compile | `.venv/bin/python -m compileall -q app tests` exited 0 | PASS |
| Dependency consistency | No broken requirements | `.venv/bin/python -m pip check`: `No broken requirements found.` | PASS |
| Local HTTP startup | Streamlit responds | `curl -I http://127.0.0.1:8501/`: `HTTP/1.1 200 OK` | PASS |
| Browser customer page | Read live concert inventory and seat status; no technical diagnostic panel | Browser showed the three `[DEMO]` concerts, one arena with STAGE, numbered front/middle positions, side/rear stands, gray inactive unmapped positions, and the compact selection summary; no DB diagnostics were shown | PASS; image not saved |
| Browser Finance page | Show current database-view KPI values and both readable charts | Finance refresh test passed; the current live test-view aggregate is gross TRY 1,900.00, refunds TRY 975.00, net TRY 925.00, 170 seats, 12 sold, 158 available and 0 held | PASS; isolated test-data snapshot |

These Finance values are a point-in-time snapshot of the isolated test
database, not actual sales. Acceptance fixtures remain visible in finance
reporting by design, while customer discovery excludes them.

### Arena UI live MySQL validation — 2026-12-08 21:09

The arena checks ran against the same isolated MySQL 8.0.46 database. The
latest acceptance test exercised Streamlit session state only; it did not
create an order or alter seat inventory.

| Test | Expected result | Actual result | Status |
|---|---|---|---|
| Live inventory and block summary | Show only configured MySQL blocks/seats, with current status and price | The demo concert returned 18 seats: 6 each in `DEMO-A-VIP` (TRY 2,400), `DEMO-A-ORCH` (TRY 1,450), and `DEMO-A-BALC` (TRY 850). They map illustratively to `001`, `004`, and `B1`; the other arena positions have no configured block and remain disabled | PASS |
| Block and seat interaction | Open a block and allow direct seat selection | AppTest opened the real VIP and Orchestra blocks and selected database seat IDs; the browser showed clickable seat buttons and status legend | PASS |
| Cross-block selection | Keep prior choices while opening another block and allow a selected seat to be toggled off | The acceptance UI test selected across VIP and Orchestra, retained all six choices, then deselected one by clicking it again | PASS |
| Non-available seat gating | Held, sold, and unavailable seats cannot be selected | Unit tests confirm HELD/BLOCKED/unknown statuses are non-selectable; earlier live inspection rendered an actual SOLD seat disabled. No HELD seat was present in the current demo inventory | PASS for guards and SOLD; HELD not observed live |
| Per-order selection limit | Do not permit more than the concert's configured maximum | The sixth seat remained selected; the seventh attempt showed the user-facing limit warning and was not added | PASS |
| No premature persistence | Selecting seats alone must not create an order or change seat inventory | Orders count was unchanged and all selected seats remained AVAILABLE after the UI test; reservation checkout was not submitted | PASS |
| Reservation persistence | Submit a reservation through the existing transaction/locking path | Not part of this arena UI test; existing live acceptance tests 04–06 separately cover reservation, rollback, timeout, payment and ticket operations | NOT TESTED IN ARENA UI TEST |

## Next gated steps

1. Exact MySQL error numbers 1451/1452 remain unobserved on this local InnoDB
   server; the tested operations returned 1217/1216. The application maps
   both the requested and observed numbers to user-friendly messages. Do not
   report the exact-errno requirement as passed without a server that emits
   1451/1452.
2. The least-privilege application account cannot inspect event metadata.
   The event and scheduler were verified with the local test administrator;
   the application correctly reports that DBA verification is needed instead
   of claiming the event is absent.
3. Dashboard test data and financial/scan audit records remain in this
   disposable test schema; no protected financial or audit records were deleted.
4. No final `02_data_seed.sql` or `03_business_queries.sql` was supplied.
   `sql/demo_data.sql` is a separate, temporary DML-only demo fixture, not the
   final team seed. The live acceptance suite creates uniquely named temporary
   fixtures and is not a replacement for either handoff.
5. Running the live suite repeatedly intentionally leaves the temporary
   acceptance records, including protected refunds/tickets/scan history, in
   the isolated test database. The dashboard numbers above are test data, not
   reported concert revenue.
