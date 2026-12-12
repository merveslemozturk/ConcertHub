# MySQL Test Results — Isolated MySQL 8 Acceptance Run

**Environment last checked:** 2026-12-08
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

The latest full acceptance run, completed on 2026-12-12 at 00:59 local time,
executed all 16 tests in `tests/mysql_acceptance.py`; the suite reported
**16 passed, 0 failed, 0 skipped**. The expired-payment case uses an order
inserted with an old creation timestamp because the supplied trigger correctly
rejects later edits to `Orders.created_at`. The exact MySQL FK errno variance
remains unobserved as a pass: this server emitted 1217/1216, not 1451/1452.

| Test | Expected result | Actual result on MySQL 8.0.46 | Status |
|---|---|---|---|
| 01 — Connectivity and views | Connect to the test schema; find required tables/views; read seat, sales and refund views | Connected using the limited app account; schema checks and live view reads succeeded | PASS |
| 02 — Service CRUD and staff lifecycle | Create/read/update/delete an empty concert; update a seat price; create, deactivate and reject inactive staff login | All operations completed against the test schema; the empty concert was removed; financial/scan records were not touched | PASS |
| 03 — Duplicate, FK, CHECK and trigger errors | Receive 1062, 1451/1452, 3819 and 1644 from actual invalid operations | Server emitted 1062, 1217 (FK delete restriction), 1216 (FK reference), 3819 and 1644; each operation rolled back | PASS for tested operation/error-family paths |
| 03a — Exact FK errno requirement | Observe exact MySQL errors 1451 and 1452 | This MySQL/InnoDB instance emitted 1217 and 1216 instead. Application message mapping includes both errno variants, but 1451/1452 were not observed live | FAIL — exact codes not verified |
| 04 — Atomic and concurrent reservation | Reject an unavailable seat without holding any other group seat; only one concurrent same-seat reservation wins | Conflicting group left the remaining seat available; concurrent requests produced one reservation and one rejection | PASS |
| 05 — Failed payment and timeout | Failed/expired orders release seats; a late simulated success is not captured or ticketed | Failure and expiry released seats; late success became MySQL `Payments.status=FAILURE` with `TRAINING_PAYMENT_AFTER_EXPIRY`; no ticket was issued | PASS |
| 06 — Ticket, gate and analytics | Issue only after successful payment; record scans; reject repeat use; do not create refunds | Paid order created a ticket; early/wrong-concert/valid/duplicate scans were classified and logged; the test order had zero Refunds rows and live revenue totals matched | PASS |
| 07 — Non-refundable policy and cancellation | Persist the non-refundable policy; cancellation must not refund or alter paid orders/payments | Concert row stored the fixed non-refundable policy; cancel action marked the concert CANCELLED, preserved PAID/SUCCESS history, and created zero refund rows | PASS |
| 08 — Service authorization | Reject an unauthorized role and authenticate an active staff account | FINANCE-only analytics and ADMIN-only operation checks rejected the GATE_STAFF actor; bcrypt-backed test login succeeded | PASS |
| 09 — Customer and management filtering | Show the four requested public concerts; hide acceptance fixtures from Admin concert/seat management while retaining their history | MySQL public query returned IDs 147, 26, 27 and 28 only; management query excluded Acceptance fixtures; Gate Staff query still includes historical records | PASS |
| 10 — Role portal rendering | Render ADMIN, FINANCE and GATE_STAFF; Diagnostics only to ADMIN; no refund processing tab | All three AppTest portal renders completed without exceptions; diagnostics appeared only for ADMIN; the Admin Refunds tab is absent | PASS |
| 11 — Admin UI CRUD | Admin forms must write/read/update/delete a test-only empty concert in MySQL | UI-created DRAFT concert was read and updated in MySQL, stayed out of customer discovery, then was deleted | PASS |
| 12 — Finance refresh | Dashboard refresh must reflect a changed live view value | Deactivating one available demo seat changed the Available Seats KPI by exactly one on refresh; the seat was reactivated in `finally` | PASS |
| 13 — Arena UI selection | Render configured MySQL blocks/seats; preserve cross-block selection; toggle seats; enforce the six-ticket limit without creating an order | AppTest selected six real seats across VIP and Orchestra, rejected the seventh, toggled one selection off, confirmed summary fields, verified seats remained AVAILABLE, and confirmed Orders count did not change | PASS |
| 14 — Customer home | Render current on-sale events and their live inventory | AppTest rendered the premium home from MySQL; discovery query returned the four requested concerts | PASS |
| 15 — Staff login and guest checkout | Verify bcrypt login and allow checkout without account registration | Valid/invalid staff login paths and guest checkout route passed; no registration flow was required | PASS |
| 16 — Admin batch seat pricing | Apply one shared price to several seats created from the interactive arena map | AppTest selected two unconfigured seats, created both in MySQL at TRY 250, then repriced both to TRY 275; test concert and seats were cleaned up | PASS |

### Supporting checks and current dashboard observation

| Check | Expected result | Actual result | Status |
|---|---|---|---|
| Local unit tests | All focused unit tests pass | `.venv/bin/python -m unittest discover -s tests -p 'test_*.py'`: `Ran 18 tests ... OK` | PASS |
| Python compilation and Pylance syntax | Changed Python modules have no syntax errors | `py_compile` succeeded; Pylance reported no syntax errors in app, services, or MySQL acceptance tests | PASS |
| SVG block-selection logic | Block labels select a whole section; individual seats can be toggled; keep the 500-seat limit | Node executed the actual SVG selection functions: selected all 24 seats in 001, added 002, toggled one seat, deselected/reselected a block, then selected exactly 500 across the arena | PASS for component logic; browser click-to-MySQL flow not directly exercised |
| Dependency consistency | No broken requirements | `.venv/bin/python -m pip check`: `No broken requirements found.` | PASS |
| Local HTTP startup | Streamlit responds | `curl -I http://127.0.0.1:8501/`: `HTTP/1.1 200 OK` | PASS |
| Browser customer page | Read live concert inventory and seat status; no technical diagnostic panel | Earlier browser inspection showed the customer arena and no diagnostics; the current four-concert result was rechecked with live MySQL/AppTest | PASS; no new screenshot saved |
| Finance live MySQL snapshot | Show current view-derived revenue and seat totals | Gross TRY 11,800.00; historical refunds TRY 2,000.00; net TRY 9,800.00; 332 assigned seats, 33 sold, 298 available and 1 held | PASS; isolated acceptance-test data, not actual sales |

These Finance values are a point-in-time snapshot of the isolated test
database, not actual sales. The historical refund total comes from pre-existing
test records; the latest no-refund acceptance cases created no Refunds rows.
Acceptance fixtures remain in historical/financial queries, while customer
discovery and concert/seat management hide them.

### Arena UI live MySQL validation — 2026-12-12

The arena checks ran against the same isolated MySQL 8.0.46 database. Bulk
pricing was persisted using two temporary seats and verified at two prices;
the temporary concert and seat assignments were removed. The JavaScript test
exercised block selection in isolation; a real browser click through to the
MySQL write was not directly exercised.

| Test | Expected result | Actual result | Status |
|---|---|---|---|
| Live inventory and full arena | Render the arena layout without inventing purchasable inventory | SVG contains 500 positions; customer-side availability, price, block and status come from live MySQL, while unconfigured positions remain unavailable | PASS |
| Admin block and seat choices | Click a block label to select its configurable seats, or click individual chairs | Actual component logic selected all 24 positions in 001, retained choices in 002, and allowed individual deselection | PASS for component logic |
| Shared price persistence | Apply one price to more than one selected seat | Live Admin AppTest created two MySQL assignments at TRY 250 and updated both to TRY 275 | PASS |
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
5. Running the live suite repeatedly intentionally leaves temporary acceptance
   records, including protected tickets and scan history, in the isolated test
   database. The dashboard numbers above are test data, not reported concert
   revenue; existing refund history is retained read-only.
