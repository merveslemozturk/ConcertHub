# Client & Endpoint Developer Report

**Project:** ConcertHub — Smart Concert Ticketing and Seat Reservation System  
**Squad:** 18  
**Role:** Client & Endpoint Developer (CED)  
**Status:** On 2026-12-13, the isolated test database and AID seed were
installed on local MySQL 8.0.46 and the application was tested end to end:
customer purchase, declined payment, delivery resend, refunds, concert
create/update/delete, the Finance and Gate portals, error 1062 in the UI, and
the six business queries. Items that were not verified are listed in Section 7.

## 1. Application and Database

ConcertHub is a Streamlit application using Python, mysql-connector-python,
Pandas, Plotly, python-dotenv, and MySQL/InnoDB. Database operations are
parameterized and use explicit transaction commit/rollback handling. The
application does not create, migrate, drop, or reset the database.

`sql/01_schema_ddl.sql` is the single authoritative schema. It defines the
11-table database, including `DocumentSequences` for gapless document
numbering; trigger-generated `Payments.receipt_no` and `Refunds.refund_no`;
the masked views `v_orders_masked` and `v_ticket_deliveries_masked`; and the
existing business views, triggers, procedure, and event. There is no
`IssuedDocuments` table. Masked views, gapless document numbering, the
500-physical-seat limit, and positive seat/ticket price constraints are
present in the authoritative DDL. The database enforces the seat limit with
`trg_seats_bi` and requires `ConcertSeats.price > 0` and
`Tickets.price_paid > 0`.

The source DDL begins with `DROP DATABASE IF EXISTS concerthub`; it must never
be run against populated or shared data. On 2026-12-13, local MySQL 8.0.46
successfully initialized `concerthub_lab3_test` with
`sql/01_schema_ddl_test.sql` and `sql/02_data_seed_aid100.sql`. The counts were
Users 4, Concerts 4, Seats 100, ConcertSeats 400, Orders 20, Payments 18,
Refunds 2, Tickets 31, TicketDeliveries 32, ScanLogs 18, and
DocumentSequences 2 (631 total), matching the AID report. Order states were
14 PAID, 2 REFUNDED, 2 FAILED, 1 EXPIRED, and 1 PENDING. Do not treat the
older `concerthub_test_squad18` database as current-schema verification.

## 2. Implemented Application Flows

The customer portal supports concert discovery, live MySQL seat selection,
guest checkout, reservation countdown, mock payment, ticket confirmation,
QR-code display, PDF download, and order lookup. The Order ID is shown at
checkout, after payment, on the ticket card and on every PDF page, and a
message states that the tickets were sent by e-mail and SMS (simulation; no real
message is sent). A customer can find an order with Order ID + email, email +
phone number, or email + ticket number; a failed lookup returns one neutral
message. The interface uses a light theme from `.streamlit/config.toml`. Payment is simulated with a
mock provider page: no card data is collected (BR-07). The result is written
to the Payments table as a real provider callback would. Tickets are issued
only after successful payment.

### Admin CRUD

- **Concerts:** ADMIN can create and update concerts, cancel a concert
  (marking it `CANCELLED` and expiring its pending orders), or delete it when
  database references permit. The application rejects deletion when tickets
  have been issued; restrictive foreign keys can also prevent deletion.
- **Seats and pricing:** ADMIN can create a physical seat and assign it to a
  concert, assign an existing active seat, create seats from unconfigured
  arena positions, apply one price to multiple selected seats, and reprice
  available seats. Unsold, unheld seats can be activated or archived; sold or
  held seats cannot be archived through this operation.
- **Orders:** ADMIN can read order summaries and seat/payment status. The
  customer booking flow creates orders; the Admin order screen is not
  described as an order-edit or delete form.

### Staff roles and permissions

Authentication uses bcrypt. Role checks run in the application services as
well as the UI:

- **ADMIN:** concert and seat/pricing management, order and refund management,
  ticket-delivery resend, staff account creation/deactivation, and database
  diagnostics.
- **FINANCE:** live analytics dashboard with revenue, seat occupancy, and
  historical refund totals.
- **GATE_STAFF:** ticket validation and entry history.
- **Customers:** guest checkout and order lookup; customer accounts are not
  required.

Ticket delivery (BR-15) is simulated: no real SMTP or SMS provider is
integrated. Every delivery attempt is recorded in `TicketDeliveries`; failed
attempts store an error message and can be resent by an admin.

## 3. Payment, Refund, and Document Number Rules

The mock provider page first creates an `INITIATED` `Payments` row for the
exact total of the held seats. On successful mock payment, the transaction
updates `Payments` to `SUCCESS`, updates the order to `PAID`, and then inserts
the tickets, in that order. A rejected payment becomes `FAILURE`, the order
becomes `FAILED`, and held seats are released; no tickets are issued.

The ADMIN refund screen reads eligibility from `v_refund_eligibility` and
supports refund initiation, completion, and history. The workflow changes a
refund from `INITIATED` to `SUCCESS`; trigger-generated refund numbers and
order/ticket status changes are not manually assigned by the application.
Eligibility is 100% at least 168 hours before the concert, 50% from 48 to
less than 168 hours, 0% less than 48 hours before, and 100% for a cancelled
concert. A successful payment received after a reservation hold expires uses
the `LATE_PAYMENT` reason and is refunded without issuing a ticket. Refunds
reach their orders through `Payments`; `Refunds` has no `order_id` column.

`Payments.receipt_no` and `Refunds.refund_no` are generated by database
triggers using `DocumentSequences`; the application does not allocate either
number.

## 4. Analytics and Privacy

The Finance dashboard reads live rows from `v_concert_sales_summary`, which
supplies seat counts, occupancy inputs, gross/refunded/net revenue, and
check-in totals. The charts and KPIs are recalculated from those database
results on refresh. The ADMIN order report reads `v_order_summary`; the ADMIN
refund eligibility list reads `v_refund_eligibility`; and seat availability
and status are read from `v_concert_seat_status`. The FINANCE
portal also has *Orders (masked)* and *Deliveries (masked)* tabs that read only
from `v_orders_masked` and `v_ticket_deliveries_masked` (KVKK) through
role-checked functions in `app/services/analytics.py`; Finance never reads
`v_order_summary`.

## 5. Business Rules and Arena

Seat reservation uses row locking and transactional rollback to prevent
partial group holds. The UI shows only seats present in the selected concert's
MySQL inventory as purchasable; the order limit comes from the concert record.
The AID package contains 100 seats across two blocks for its test scenario;
this is not a reduction of the schema's 500-seat venue maximum. The Admin map
allows bulk selection and shared pricing while preserving the database's
positive-price and seat-status constraints.

## 6. Validation Status

The verified results and unverified checks are distinguished below. Full
evidence with screenshots is in the CED section of the final report and in
`docs/mysql_test_results.md`.

### Database exception messages

`friendly_database_error` converts these MySQL error numbers to user-facing
English messages:

| MySQL error | User-facing message |
|---|---|
| 1062 | This record already exists. Check the concert, seat, ticket, or reference number. |
| 1451 | This item is still referenced by other records and cannot be deleted. |
| 1452 | A referenced record does not exist. Refresh the form and select a valid item. |
| 3819 | The values do not meet a database validation rule. Review the required fields and formats. |
| 1644 | For a trigger message beginning `BR-`, `Business rule BR-XX rejected this action: <trigger details>`; otherwise, `A ConcertHub business rule rejected this action.` |

The implementation also maps MySQL 1217 to the 1451 delete-restriction
message and 1216 to the 1452 missing-reference message. It does not expose
raw trigger details except the BR identifier and its rule text for 1644.

| Requirement | Implementation evidence | Verification status |
|---|---|---|
| Interactive application | Streamlit UI backed by MySQL services and role-gated portals | Verified: customer, ADMIN, FINANCE and GATE_STAFF portals ran against live MySQL |
| CRUD lifecycle | Concert create/update/cancel/delete (delete subject to tickets and foreign keys); seat create/assign/reprice/activate/archive; customer order creation and Admin order read | Verified for concerts: a test concert was created, its title updated, and a second test concert deleted through the UI; results confirmed in MySQL. Seat pricing/archive and concert Cancel were not exercised in this run |
| Database errors | `friendly_database_error` maps 1062, 1451/1452, 3819, and 1644 to the messages above | Verified: 1062 shown as a user-friendly alert in the Staff tab (duplicate email). 1062 and 1451 were also reproduced in MySQL Workbench. The 1451 message was not shown in the UI |
| Live analytics | Finance dashboard from `v_concert_sales_summary`; order/refund reports from `v_order_summary` and `v_refund_eligibility`; seat status from `v_concert_seat_status` | Verified: Finance figures checked against the seed; the six business queries were run and match the AID report (Q1-Q3 have expected values there) |
| Payment and tickets | Mock payment, ticket issuance, QR generation, and PDF output | Verified: successful payment issued three tickets with QR codes and a PDF; declined payment set the order to FAILED and released the seats. `receipt_no` generation was not checked separately |
| Refund and delivery | `INITIATED` -> `SUCCESS`, `LATE_PAYMENT`, simulated delivery records, and Admin **Resend** | Verified: automatic EMAIL/SMS `SENT` rows, Admin Resend (`triggered_by` set), and two refunds completed with generated `refund_no`. The `LATE_PAYMENT` case was not tested |
| 100-seat AID data | Seed and six business queries are in the repository | Verified: row counts total 631 and match the AID report; reservation concurrency (error 1644, no partial hold) and the 500-seat limit were tested |

`docs/mysql_test_results.md` records the 2026-12-13 run against the current
DDL and AID seed. Its section on the older test schema is historical only.

## 7. Remaining Work

Not verified in the 2026-12-13 run:

1. `LATE_PAYMENT` refund case and the automatic hold-expiry MySQL event.
2. `tests/mysql_acceptance.py`; it is locked to port 3307 and was not run on
   the local port 3306 server (the unit tests pass).
3. `receipt_no` generation was not checked separately, and the 1451 message was
   not shown in the UI (it was reproduced in MySQL Workbench).
4. Q4-Q6 have no expected tables in the AID report to compare with.

Demo staff accounts are created locally with `scripts/seed_demo_staff.py`
(it accepts only `127.0.0.1:3307`; the port can be overridden in a local
session). The four AID-seeded staff password hashes are placeholders and cannot
be used to sign in. No passwords are stored in the repository.

## 8. Individual AI Audit Reflection

The CED reflection on the AI audit is written in the CED section of the final
report. In short: the audit's points on payment verification and permissions
apply because payment is a test-mode simulation and the test setup uses one
MySQL account; the application checks the user's role in each service
function, and `friendly_database_error` handles the database errors. Checks
listed in Section 7 were not executed and are not presented as passing.
