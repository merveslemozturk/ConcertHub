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

The supplied `sql/01_schema_ddl.sql` is preserved for reference. **Do not run it
against an existing database:** its first statement is `DROP DATABASE IF EXISTS
concerthub`. A disposable, explicitly approved development database is required
if the team wants to execute that script. The application never executes DDL.
`sql/01_schema_ddl_test.sql` is a separate derived test copy with that DROP
removed and the schema renamed to `concerthub_test_squad18`. It fails rather
than overwriting if that schema already exists. Run it only after confirming
the connected server is the isolated MySQL 8 test instance.

The current SQL creates raw-PII view `v_order_summary`, but no masked views or
gapless document sequence. These remain Database Designer coordination items;
the application does not modify the schema.

The DDL also does not enforce the 500-seat cap (the application enforces it
when assigning seats), and it allows zero-priced seats even though payment
amounts must be positive. An all-zero order is therefore rejected by the
application; confirm free-ticket policy and any database-level capacity rule
with the Database Designer.

## Setup

1. Install Python and MySQL 8. Confirm the server is running and ask the
   Database Designer for the approved database name and least-privilege app
   account.
2. From the project root, create a virtual environment and install dependencies:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   python -m pip install -r requirements.txt
   ```

3. Create a local environment file and edit it with your own connection details:

   ```bash
   cp .env.example .env
   ```

   Never commit `.env` or paste database passwords into source code.
4. Ensure the existing MySQL database has the tables, views, triggers, stored
   procedure and event described by the supplied DDL. Create production staff
   accounts only through the team's approved process. The optional demo staff
   script below is restricted to the isolated local test database.
5. Start the application:

   ```bash
   streamlit run run_app.py
   ```

The application checks connectivity and required objects using
`information_schema`; it does not change schema state. Detailed database
diagnostics are shown only inside the ADMIN portal, not on the customer page.
For the isolated test setup, this check has been verified against the live
MySQL 8 instance below.

### Local isolated acceptance server

The current macOS test setup uses a separate MySQL 8.0.46 instance at
`127.0.0.1:3307`, with data under
`~/Library/Application Support/ConcertHub/mysql8-test-data`. The pre-existing
Homebrew MySQL 9.7 instance on port 3306 is separate and must not be used for
these tests. A local admin credential file is stored outside the repository;
the application uses the limited test account in the ignored `.env`.

The DDL was installed from `sql/01_schema_ddl_test.sql`, not the original
schema file. That test-only copy has the destructive DROP removed and uses
`concerthub_test_squad18`. Do not change the target database/port when running
the acceptance suite.

### MySQL Workbench connection

Workbench 26.10.0 is installed. Its GUI connection profile has **not yet been
created or verified**. To create one for the isolated test instance:

1. Open MySQL Workbench. On the home screen, choose the **+** beside
   **MySQL Connections**.
2. Set **Connection Name** to `ConcertHub MySQL 8 Test` and **Connection
   Method** to `Standard (TCP/IP)`.
3. Enter **Hostname** `127.0.0.1`, **Port** `3307`, **Username**
   `concerthub_test_app`, and **Default Schema**
   `concerthub_test_squad18`.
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

   Expected values begin with MySQL `8.0.46`, port `3307`, and schema
   `concerthub_test_squad18`. Stop if the port or schema differs; do not run
   scripts against the pre-existing MySQL 9.7 instance on port 3306.

The Workbench account is intentionally limited to the test schema. Do not run
the original `sql/01_schema_ddl.sql` from Workbench; it contains a destructive
DROP DATABASE statement. The test DDL has already been installed in the
isolated test schema.

### Temporary demo inventory

`sql/demo_data.sql` is a DML-only, repeatable demo fixture for the isolated
test database. It inserts three future `[DEMO]` concerts and VIP, Orchestra,
and Balcony seat categories at different prices. It is not the final team seed
and does not replace `02_data_seed.sql`. Use the Workbench profile above and
confirm the schema before opening and executing this file. It requires an
active ADMIN row to assign `created_by`. The script does not delete or replace
financial records, tickets, or scan history.

Customer discovery hides `Acceptance ` fixtures; `[DEMO]` records remain
visible and are clearly labelled. Finance reports can include acceptance-test
fixtures, so those reports must be presented as isolated test data, not actual
sales.

## Portals

- **Customer:** browse concerts, view a colour-coded arena map, reserve up to
  the concert limit, inspect the hold countdown, and retrieve order/ticket
  confirmation using order ID and email. Arena blocks, seat statuses, row/seat
  numbers and prices are read from MySQL; users select available seats by
  clicking them directly.
- **Admin:** manage concerts, seats/prices, orders, and staff activation.
  Block labels select a whole arena section; individual chairs remain selectable.
- **Finance:** live KPI dashboard and sales reports from MySQL views. Existing
  refund totals are read-only historical figures.
- **Gate staff:** validate QR tokens or serial numbers manually, capture a QR
  with the browser camera, upload a QR image, and inspect entry history. Camera
  access depends on browser permission and camera hardware.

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
accounts into **only** `127.0.0.1:3307/concerthub_test_squad18`. It refuses
remote hosts, other ports/schemas, and non-MySQL-8 servers, requires an explicit
confirmation flag, hashes generated passwords with bcrypt, and never updates
existing accounts. It is not a production or final seed file.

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

Never include the printed passwords in source control, screenshots, or reports.
This script has not been run as part of implementation; no demo staff
credentials have been created or tested by it.

### Digital tickets and QR scanning

After a successful training payment, the customer view renders one ticket per
issued seat with the QR generated from its stored MySQL token and offers a
downloadable multi-page PDF. **Find my order** retrieves the same active ticket
details. Failed payments do not issue tickets. Gate staff may validate the
displayed QR with a camera capture or uploaded image; image decoding is local
to the app, and the decoded token is passed to the existing MySQL-backed gate
validator so valid and rejected attempts continue to be audited in `ScanLogs`.
Tickets are displayed in the app; the application does not send email or SMS.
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

`sql/proposed_arena_500_seat_seed.sql` is a separate **proposal only** for
reviewing a full 500-seat demo inventory. Based on the existing 54 demo seat
records, it proposes 446 additional seat records and completes each existing
demo concert's assignment count to 500 using proposed category prices. It has
not been run and must not be executed without explicit approval; it does not
replace the final team seed file.

Training payments are stored in MySQL to demonstrate the database lifecycle.
They are **not real transactions**: no payment processor, email, or SMS provider
is contacted. Concert tickets are non-refundable; the application does not
create refunds, and existing financial/refund records remain untouched. The
supplied refund tables/views are retained for schema compatibility and
historical reporting. The existing delivery table remains part of the schema
but the application no longer queues email/SMS delivery.

## Validation

Run local tests and syntax checks:

```bash
python -m unittest discover -s tests
python -m compileall -q app tests
```

The automated unit tests include QR image round-tripping, PDF page generation,
and seed-script safety guards; they do not substitute for the live MySQL
acceptance tests.
The live database tests require an approved test database and credentials; do
not run destructive seed or DDL scripts against shared data.

With the isolated local MySQL 8 test server running, execute the opt-in live
suite:

```bash
.venv/bin/python tests/mysql_acceptance.py
```

It creates uniquely named temporary users, concerts, orders, tickets, and scan
logs in `concerthub_test_squad18`; it does not create refund rows. Financial
and admission audit records are intentionally not deleted. This suite is not
`02_data_seed.sql` and does not replace the Business Owner/seed handoff.

The suite expects the three demo concerts, including an available Balcony seat
for the live dashboard refresh check. If they are absent, run
`sql/demo_data.sql` once against the isolated test schema before starting the
suite.

## Current project inputs

- `sql/01_schema_ddl.sql` — supplied schema, copied without modification; unsafe
  to execute on a populated database because it drops the named schema.
- `DD_schema_changes.md` and the Business Owner PDF — source integration rules.
- `02_data_seed.sql` and `03_business_queries.sql` were not present at handoff.
