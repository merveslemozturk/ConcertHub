# Client & Endpoint Developer Report — Technical Evidence Draft

**Project:** ConcertHub — Smart Concert Ticketing and Seat Reservation System  
**Squad:** 18  
**Role:** Client & Endpoint Developer (CED)  
**Status:** Evidence-backed draft; the final AI-audit reflection and saved
application screenshots are still pending. One exact MySQL FK errno requirement
is not verified on the available server; see the test table below.

## 1. Application Architecture and Technologies

The client uses Streamlit and Plotly. Database access is isolated in
`app/database.py`; role-checked operations live in `app/services/`; English UI
flows are in `app/app.py`. Configuration comes from `.env`. The application is
designed for Python, mysql-connector-python, Pandas, Plotly, python-dotenv and
bcrypt. It does not create a replacement schema or use a local/in-memory
database.

## 2. Live MySQL Database Connectivity

The app opens MySQL connections from environment variables, uses parameterized
queries, and provides commit/rollback transaction handling. Startup checks the
expected table and view names through `information_schema`. The application was
connected to the isolated MySQL 8.0.46 test instance on
`127.0.0.1:3307`/`concerthub_test_squad18` using a local limited-privilege
account. The pre-existing MySQL 9.7 service on port 3306 was left untouched.

Environment inspection found Python 3.13.7 and the MySQL CLI tools. The
separate MySQL 8.0.46 data directory is under the user's Application Support
folder; Workbench 26.10.0 is installed. The original 9.7 `mysqld` binary
reports a missing Homebrew library and its service account was not
authenticated; that separate instance was not changed. The test DDL created
10 tables, four views, 22 triggers, one procedure, and one enabled expiry event.
Python dependencies are installed in the ignored local `.venv/`.

The supplied schema script starts with `DROP DATABASE IF EXISTS concerthub`.
It was copied unchanged for reference and has **not** been executed. Only the
separate, DROP-free `sql/01_schema_ddl_test.sql` was run against the uniquely
named isolated test schema.

## 3. Interactive Working Application

Implemented screens include guest concert discovery, visual seat status,
guest order lookup and confirmation, an explicitly simulated payment flow,
staff sign-in, and ADMIN, FINANCE and GATE_STAFF portals. The application does
not collect card data, TCKN, or staff credentials in reports. No payment,
email, or SMS provider is integrated; training payments are labelled as
simulations, and tickets are displayed in the application rather than sent.

The customer seat picker presents one arena overview with the stage, front
sections, side stands, and a curved rear area. Clicking a mapped block opens
its real database seats; available seats can be selected/deselected while
held, sold, and inactive seats are disabled. The compact right-side summary
updates blocks, seat labels, category, price, count, and total and keeps
selections while switching blocks. No order is created until the existing
reservation form is submitted.

## 4. Complete CRUD Lifecycle

The live acceptance run verified the Admin UI's concert CREATE, READ, UPDATE,
and DELETE lifecycle against MySQL using an empty test-only concert.
Service-level tests also verified seat-price updates and staff creation,
deactivation, and inactive-login rejection. Reservation, training-payment,
ticket, delivery-queue, and scan workflows were exercised against MySQL.
Concert ticket sales are non-refundable; the app does not create refunds.
Existing financial rows and scan history are preserved. This is not evidence
that every listed workflow has a complete end-to-end UI CRUD form. Concert
deletion is blocked when dependent records prevent it.

## 5. Database Exception Handling

The client maps MySQL errors 1062, 1451/1217, 1452/1216, 3819 and 1644 to
English user-facing messages. Live MySQL emitted 1217 for a foreign-key delete
restriction and 1216 for an invalid reference; exact variants 1451/1452 were
not observed. Trigger messages that identify a BR rule preserve that
identifier. Live tests verified duplicate, FK, CHECK and trigger error paths.

## 6. Live Analytics Dashboard

Dashboard data is queried on demand from `v_concert_sales_summary`. The app
displays revenue, net revenue, sold/available/held seats, occupancy, historical
refund totals, revenue-by-concert and seat-occupancy charts. Refund totals are
read-only; no refund processing or refund-report section is offered. Order
summaries are restricted to ADMIN because the existing `v_order_summary`
exposes raw customer name and email.

## 7. Business Rule Integration

The application uses ordered `SELECT ... FOR UPDATE` seat-row locks for group
reservations and rolls back the full group if any seat is unavailable. Live
tests verified one-winner concurrent reservation, failed/expired seat release,
ticket issue after a successful training payment, ticket serial validation,
duplicate scans, and scan history. Role checks are enforced in service
functions as well as in UI navigation. No email or SMS delivery is offered by
the application; existing delivery schema records are not changed.

The arena view reads statuses and prices from the existing MySQL view. It uses
the concert's configured per-order limit, and the 500-seat UI capacity check
and existing Admin inventory guard remain in place. The reservation service,
transaction handling, and seat-row locks were not changed for this UI work.
The map uses only configured database seats; unconfigured and unmapped
positions are gray and inactive.

The schema has `pos_x`/`pos_y` seat columns but no authoritative block-to-zone
mapping, and no separate category column. Category labels are inferred only
when recognizable text such as VIP, ORCH, or BALC appears in the stored block
name; otherwise the UI leaves the block unmapped and disabled. In the current
demo, `DEMO-A-VIP`, `DEMO-A-ORCH`, and `DEMO-A-BALC` are shown illustratively
at `001`, `004`, and `B1`. These are UI mappings, not approved physical
positions; no database blocks or seats were fabricated. See
[schema_coordination.md](./schema_coordination.md). No SQL file or database
schema was changed.

The supplied schema does not contain masked views or gapless sequential
document-number objects. These are explicitly pending Database Designer
coordination; no schema alteration has been made.

## 8. Functional Testing and Validation

The full acceptance suite, including a live-database-backed arena interaction
case, passed **13/13 test methods** on the isolated MySQL 8.0.46 database on
2026-12-08. The arena test selected six seats across two mapped blocks,
rejected a seventh, confirmed that selections alone create no order, and
confirmed that the MySQL seats remained AVAILABLE. The suite does **not**
satisfy the separate exact-code requirement for 1451/1452: this server emitted
1217 and 1216 for those operations. Refer to
[mysql_test_results.md](./mysql_test_results.md) for expected versus actual
results for every live acceptance case.

| Instructor requirement | Evidence | Status |
|---|---|---|
| Interactive Working Application | Streamlit connected to isolated MySQL 8. Browser showed the single-arena layout with live blocks and inventory; ADMIN, FINANCE, and GATE_STAFF rendered against the test DB. Training payment and delivery are simulations only. | PASS for tested flows |
| Complete CRUD Lifecycle | Admin UI CREATE/READ/UPDATE/DELETE of an empty concert verified in MySQL; seat price and staff active status changes verified through services. Order/ticket UI workflows are not claimed as a complete CRUD cycle; refunds are intentionally disabled. | PARTIAL — concert CRUD is verified; not all entity UI lifecycles are verified |
| Database Exception Handling | Real 1062, 3819, 1644, 1217 and 1216 results were observed and rolled back. The app maps both 1217/1216 and 1451/1452. | PARTIAL — exact live 1451/1452 not observed |
| Live Analytics Dashboard | Finance KPIs, sales chart, occupancy chart and reports use the supplied MySQL views. Refresh test confirmed a live available-seat KPI change, then restored the seat. | PASS |

| Additional validation | Expected result | Actual result | Status |
|---|---|---|---|
| Local unit tests | Focused tests pass | `python -m unittest discover -s tests -p 'test_*.py'`: 18 tests passed | PASS |
| Python compilation / dependencies | No syntax or dependency errors | Changed Python modules passed `py_compile`; Pylance reported no syntax errors | PASS |
| Streamlit HTTP | App responds locally | HTTP 200 | PASS |
| Customer acceptance filtering | Acceptance fixtures hidden, demo concerts shown | Confirmed by live query and browser page | PASS |
| ADMIN / FINANCE / GATE_STAFF | Each portal renders; Diagnostics is ADMIN-only | All three AppTest renders passed; diagnostics visibility matched role | PASS |
| Interactive arena UI | Real MySQL blocks/seats display; cross-block selection persists; seat toggles and six-ticket maximum work; no fake seats or premature order | Latest live acceptance test selected six seats, rejected the seventh, toggled one seat off, kept cross-block choices, and verified no order or seat-state write. Browser showed the stage, sections, gray unmapped positions and compact summary. An actual SOLD seat was previously observed disabled; no HELD row exists in current demo data. | PASS for tested cases; reservation not submitted from arena |
| Workbench GUI connection | Connected session to test schema | Workbench is installed, but GUI profile/connection has not yet been completed | NOT TESTED |

See [mysql_test_results.md](./mysql_test_results.md) for measured outputs and
the exact error-code variance. The test credentials are local-only; passwords
were not printed or committed. `02_data_seed.sql` and
`03_business_queries.sql` were not present at handoff;
`sql/demo_data.sql` is temporary demo inventory and does not replace the final
seed. Suggested evidence screenshots, none of which are represented as saved
images, are listed in [screenshot_checklist.md](./screenshot_checklist.md).

## Open schema coordination item

The supplied schema retains refund tables and views for historical financial
records, but the application now enforces a non-refundable ticket policy and
does not create new refund rows. Existing refund rows are preserved; cancellation
does not alter paid orders or payments and expires only pending orders.

The supplied DDL does not enforce the 500-seat venue cap; the application checks
it when assigning seats, but direct SQL writes could exceed it. `ConcertSeats`
permits a zero price while `Payments.amount` must be positive, so an all-zero
order cannot complete the payment/ticket lifecycle. Confirm whether the schema
should enforce the venue cap and whether free admission is in scope. Masked
views and gapless document numbering are also absent, as noted above.

## 9. Individual AI Audit Reflection

**Not finalized.** Complete the final AI audit first, then write the CED
member's personal reflection based on the verified implementation and actual
test results. This placeholder must not be submitted as a final reflection.
