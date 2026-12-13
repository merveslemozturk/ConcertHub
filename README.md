# ConcertHub

ConcertHub is a Streamlit guest ticketing and staff application for the supplied
MySQL/InnoDB schema. Application SQL uses parameterized statements and reads
analytics from the four existing database views. It does not create, migrate,
drop, or reset the database.

## Requirements

- macOS with Python 3.11 or newer
- MySQL 8 with the supplied ConcertHub schema and its triggers, views, procedure,
  and event installed by the database owner
- A MySQL account with only the permissions needed by the application
- Python packages listed in `requirements.txt`

`sql/01_schema_ddl.sql` is the project's **single authoritative schema**. It
defines the 11-table InnoDB model, including `DocumentSequences`, database-
generated `Payments.receipt_no` and `Refunds.refund_no`, and the
`v_orders_masked` and `v_ticket_deliveries_masked` views. It also defines the
business views, triggers, procedure, and expiry event. There is no
`IssuedDocuments` table. `trg_seats_bi` enforces the 500-physical-seat maximum;
the application also checks venue capacity when managing seats. The
`ConcertSeats.price` and `Tickets.price_paid` `CHECK` constraints require
values greater than zero, so zero prices are rejected by MySQL.

The source DDL begins with `DROP DATABASE IF EXISTS concerthub`. **Never execute
it against a populated or shared database.** The application never executes
DDL. Any migration or seed run must target a separately approved, empty test
database with the necessary MySQL privileges. The derived
`sql/01_schema_ddl_test.sql` is only for the isolated test target; it is not a
second schema authority.

## Setup

1. Install Python 3.11 or newer, MySQL 8, and the MySQL command-line client.
   Confirm the MySQL server is running.
2. From the project root, create a local environment file:

   ```bash
   cp .env.example .env
   ```

   Set the connection values and set `MYSQL_DATABASE=concerthub_lab3_test` for
   the isolated AID test setup. Never commit `.env` or put database passwords
   in source code. `MYSQL_PASSWORD` must not be empty; the application rejects
   an empty value. `.env.example` uses port `3307`; set `MYSQL_PORT` to your
   MySQL server's port (the MySQL default is `3306`).
3. If you are preparing the isolated AID test database, first ensure
   `MYSQL_USER` in `.env` is an authorized migration account; a limited
   application account may not have the required privileges. Load the settings
   and run the test-target DDL and seed in this order:

   ```bash
   set -a
   source .env
   set +a
   mysql --host="$MYSQL_HOST" --port="$MYSQL_PORT" --user="$MYSQL_USER" --password < sql/01_schema_ddl_test.sql
   mysql --host="$MYSQL_HOST" --port="$MYSQL_PORT" --user="$MYSQL_USER" --password < sql/02_data_seed_aid100.sql
   ```

   Each command prompts for the MySQL account's password. The test DDL
   drops and recreates `concerthub_lab3_test`; run it only when that database
   is disposable and contains no needed data. `sql/01_schema_ddl.sql` is the
   authoritative source and targets `concerthub`; do not run it against a
   populated or shared database. The test-target DDL has the same schema
   definitions and only changes the database name. The AID seed is synthetic
   and not idempotent; run it once, immediately after the test DDL. The
   migration account needs database DDL privileges. Before launching the app,
   set `.env` to the application's least-privilege account.
4. Install the Python dependencies:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   python -m pip install -r requirements.txt
   ```

5. Start the Streamlit application:

   ```bash
   streamlit run run_app.py
   ```

   `run_app.py` is the Streamlit entry point; run it through `streamlit`, not
   as a standalone `python run_app.py` script.

The application checks connectivity and required objects using
`information_schema`; it does not change schema state. Detailed database
diagnostics are shown only inside the ADMIN portal, not on the customer page.

### Isolated test database

Keep test connection settings in the ignored `.env` file and verify its host,
port, and database name before any database setup. On 2026-12-13, the local
MySQL 8.0.46 `concerthub_lab3_test` database was successfully initialized with
`sql/01_schema_ddl_test.sql` and `sql/02_data_seed_aid100.sql`. The seed row
counts total 631 and match the AID report; detailed counts and verified
application behavior are recorded in `docs/mysql_test_results.md`.

### MySQL Workbench connection

A Workbench profile (`ConcertHub Local`, 127.0.0.1:3306, schema
`concerthub_lab3_test`) was created and verified on 2026-12-13 with MySQL
8.0.46. To create the same profile for your own isolated test target:

1. Open MySQL Workbench. On the home screen, choose the **+** beside
   **MySQL Connections**.
2. Set **Connection Name** to `ConcertHub MySQL 8 Test` and **Connection
   Method** to `Standard (TCP/IP)`.
3. Enter the isolated test host, port, username, and schema configured in
   `.env`; do not reuse a shared or production connection profile.
4. Choose **Store in Keychain** (or the equivalent password prompt), then
   read `MYSQL_PASSWORD` from your local, ignored `.env` and enter it directly
   into Workbench. Do not paste it into chat, screenshots, source files, or
   this document.
5. Select **Test Connection**. Verify that it succeeds. Save the profile, open
   it, and confirm the schema in the SCHEMAS pane.
6. To confirm the server version, run this read-only query in a new SQL tab:

   ```sql
   SELECT VERSION(), @@port, DATABASE();
   ```

   Compare the result with the approved test host, port, and schema. Stop if
   any value differs from the intended isolated target.

Use a least-privilege app account for application testing. Do not run
`sql/01_schema_ddl.sql` from Workbench against a populated database; it
contains a destructive DROP DATABASE statement.

### AID 100-seat test data

The supplied AID package is represented by `sql/02_data_seed_aid100.sql` and
`sql/03_business_queries_aid100.sql`. The seed describes 100 physical seats in
two blocks and four concerts; 100 is the fixture size, not a change to the
DDL's 500-seat maximum. It includes order, payment, ticket, delivery, refund,
and scan examples. It was successfully loaded into the isolated test target
on 2026-12-13; its row counts match the AID report. It contains synthetic
fixed records and is not idempotent: never run it against a populated
database. On 2026-12-13 the six analytical queries were run against this
target and the results are recorded in `docs/mysql_test_results.md`. The
concurrency test (`sp_aid_hold_two_seats`, error 1644 / BR-17, no partial
hold) and the 500-seat limit were also verified there.

## Portals

- **Customer:** browse concerts, view a colour-coded arena map, reserve up to
  the concert limit, inspect the hold countdown, and retrieve order/ticket
  confirmation using Order ID + email, email + phone number, or email + ticket
  number (an Order ID is not required). After payment the Order ID is shown in
  the summary, on the ticket card and on every page of the PDF ticket, together
  with a message that the tickets were sent by e-mail and SMS (simulation).
  Arena blocks, seat statuses, row/seat numbers and prices are read from MySQL;
  users select available seats by clicking them directly.
- **Admin:** manage concerts, seats/prices, orders, and staff activation.
  Block labels select a whole arena section; individual chairs remain selectable.
- **Admin refunds:** inspect eligible orders using `v_refund_eligibility`,
  initiate and complete refunds, and review refund history. Late successful
  payments after a hold expires use the `LATE_PAYMENT` refund path. The refund
  rate is 100% at least 168 hours before the concert, 50% at least 48 hours
  before, 0% less than 48 hours before, and 100% for a cancelled concert.
- **Ticket delivery:** Ticket delivery (BR-15) is simulated: no real SMTP or
  SMS provider is integrated. Every delivery attempt is recorded in
  TicketDeliveries; failed attempts store an error message and can be resent
  by an admin.
- **Finance:** live KPI dashboard and sales, revenue, and refund reports from
  MySQL views.
  Two extra tabs, *Orders (masked)* and *Deliveries (masked)*, read only from
  `v_orders_masked` and `v_ticket_deliveries_masked` (KVKK): Finance sees masked
  names, e-mails and phone numbers and never reads `v_order_summary`.
- **Gate staff:** validate QR tokens or serial numbers manually, capture a QR
  with the browser camera, upload a QR image, and inspect entry history. Camera
  access depends on browser permission and camera hardware.

The interface uses a light theme configured in `.streamlit/config.toml`, so text
stays readable regardless of the browser's dark or light setting.

The customer landing page uses the supplied palette, locally stored licensed
concert photography, and database-backed upcoming events and available seat
prices. The current schema does not store artist, genre, or venue fields, so
the landing page omits those placeholders. Photo sources and credits are
listed in [docs/image_credits.md](docs/image_credits.md).

Staff sign-in remains backed by the existing bcrypt authentication and
role-gated session. The current schema has only `ADMIN`, `FINANCE`, and
`GATE_STAFF` user roles; it does not support customer accounts or customer
registration. Customers can continue directly as guests; the application does
not collect credentials it cannot store.

Admins can upload a concert image from the Concerts tab. Images are validated,
normalized to JPEG, and stored locally under `app/assets/uploads/`, which is
excluded from Git. They are shown on the customer concert card and checkout
summary; deployments must preserve this host directory to retain uploads. The
database has no independent concert-price field: the public starting price is
the lowest price among that concert's available seats, and individual available
seat prices remain manageable in Seats & pricing.

The Admin **Seats & pricing** tab uses the same zoomable arena map as customer
seat selection. Admins can select multiple available seats and apply one shared
price, add existing physical seats to the selected concert, or create seats at
unconfigured positions. New positions become inventory only after the Admin
saves them to MySQL; the complete batch is applied in one transaction.

### Development-only demo staff accounts

The optional seed script inserts missing ADMIN, FINANCE, and GATE_STAFF demo
accounts into **only** `127.0.0.1:3307/concerthub_lab3_test`. It refuses
remote hosts, other ports/schemas, and non-MySQL-8 servers, requires an explicit
confirmation flag, hashes generated passwords with bcrypt, and never updates
existing accounts. It is not a production or final seed file.

The four staff accounts in the AID seed have placeholder password hashes and
cannot sign in, so create demo staff accounts before using the staff portals.
`scripts/seed_demo_staff.py` accepts only `127.0.0.1:3307/concerthub_lab3_test`
by default. If your MySQL server uses the default port 3306, run it with a
port override instead (see below).

First verify that `.env` targets the isolated local test server, then run:

```bash
.venv/bin/python scripts/seed_demo_staff.py --confirm-isolated-test-db
```

The command prints one-time passwords only for accounts it creates. Sign in
through **Staff sign in** using the printed email/password and the matching
role-specific portal. Existing matching emails are left unchanged and their
passwords are not recoverable through this script. If the script refuses its
target check, stop and inspect `.env`; do not weaken the guard or point it at
another database.

**If your MySQL server runs on port 3306** (the MySQL default), set
`MYSQL_PORT=3306` in `.env` and run this from the project root instead; it
overrides only the port guard and keeps every other safety check:

```bash
.venv/bin/python -c "import sys; sys.path.insert(0,'.'); import scripts.seed_demo_staff as m; m.TARGET_PORT=3306; [print(r,e,p) for e,r,p in m.seed_demo_staff()]"
```

This creates `demo-admin@example.test` (ADMIN), `demo-finance@example.test`
(FINANCE) and `demo-gate@example.test` (GATE_STAFF) and prints a random
password for each, once. On 2026-12-13 signing in as the ADMIN demo account
was verified with these accounts.

Never include the printed passwords in source control, screenshots, or reports.
The AID seed's placeholder staff hashes are separate from passwords generated
by this optional script.

### Digital tickets and QR scanning

After a successful training payment, the customer view renders one ticket per
issued seat with the QR generated from its stored MySQL token and offers a
downloadable multi-page PDF. **Find my order** retrieves the same active ticket
details. Failed payments do not issue tickets. Gate staff may validate the
displayed QR with a camera capture or uploaded image; image decoding is local
to the app, and the decoded token is passed to the existing MySQL-backed gate
validator so valid and rejected attempts continue to be audited in `ScanLogs`.
Tickets are displayed in the app. Delivery rows are simulated; the application
does not send real email or SMS.
The confirmation and each PDF page instruct guests to save a screenshot or PDF,
warn that tickets which cannot be presented cannot be used for entry, and explain
that Gate Staff can validate either the QR code or the printed ticket number.

The arena layout never presents visual placeholders as customer inventory. It
renders configured MySQL blocks and seats in a single 500-position SVG map,
and shows empty or unmapped customer positions as gray and inactive. Admins may
explicitly configure empty positions from the separate seat-management mode.
Exact numeric block names map
to the matching visual section; otherwise recognizable VIP, Orchestra,
Tribune, and Balcony suffixes are used for an illustrative placement. Available
seats can be selected directly; held, sold, and unconfigured seats are disabled.
The map includes seat-status hover details, zoom controls, and a live order
summary. The schema has no authoritative block-to-zone mapping or separate
ticket-category field, so the Database Designer must confirm physical positions
before production use. See `docs/schema_coordination.md`.

The **ConcertHub Pay – Test Mode** flow stores mock payments in MySQL.
Payment is simulated with a mock provider page: no card data is collected
(BR-07). The result is written to the Payments table as a real provider
callback would.
On successful mock payment, the application issues tickets and creates
simulated delivery records. The Admin refund workflow uses the database's
refund-eligibility rules and trigger-generated refund number; the application
does not manually generate receipt or refund numbers. Failed and expired
payments follow the database lifecycle and do not issue tickets.

## Validation

Run local tests and syntax checks:

```bash
python -m unittest discover -s tests
python -m compileall -q app tests
```

The automated unit tests include QR image round-tripping, PDF page generation,
and seed-script safety guards; they do not substitute for the live MySQL
acceptance tests. Unit test results have not been verified for the current
validation report.
The live database tests require a separately provisioned test database and
credentials. Never run destructive DDL or seed scripts against shared data.

With the isolated local MySQL 8 test server running, execute the opt-in live
suite:

```bash
.venv/bin/python tests/mysql_acceptance.py
```

It creates temporary users, concerts, orders, tickets, and scan logs in the
configured isolated test database. Financial and admission audit records may
be retained. Run only after verifying the `.env` target and required schema.
The database and seed setup are verified; remaining live acceptance items are
listed in `docs/mysql_test_results.md`.

## Current project inputs

- `sql/01_schema_ddl.sql` — the single authoritative 11-table schema.
- `sql/02_data_seed_aid100.sql` and `sql/03_business_queries_aid100.sql` —
  supplied 100-seat AID seed and analytical/concurrency queries, for isolated
  test use only.
- `DD_schema_changes.md` and the Business Owner report — integration rules.
