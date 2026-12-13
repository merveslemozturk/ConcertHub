# MySQL Test Results

All checks below were run on 2026-12-13 against the latest schema on the CED's
own computer. Nothing here was copied from an earlier report.

Environment: local MySQL 8.0.46 (Homebrew), host 127.0.0.1, port 3306, database
`concerthub_lab3_test`. The database was created with `sql/01_schema_ddl_test.sql`
(the test-target copy of the authoritative `sql/01_schema_ddl.sql`) and seeded with
`sql/02_data_seed_aid100.sql`. Both scripts ran without errors.

## 1. Setup

| Check | Result |
|---|---|
| Server | `SELECT VERSION(), @@port, DATABASE();` returned `8.0.46`, `3306`, `concerthub_lab3_test` (MySQL Workbench, connection `ConcertHub Local`) |
| Test DDL and AID 100-seat seed | Executed without errors |
| Row counts after seed | Users 4, Concerts 4, Seats 100, ConcertSeats 400, Orders 20, Payments 18, Refunds 2, Tickets 31, TicketDeliveries 32, ScanLogs 18, DocumentSequences 2 (631 rows, as in the AID report) |
| Order status distribution | 14 PAID, 2 REFUNDED, 2 FAILED, 1 EXPIRED, 1 PENDING (as in the AID report) |

## 2. Business queries (`sql/03_business_queries_aid100.sql`) in MySQL Workbench

Run on the freshly seeded database.

| Query | Result | Comparison |
|---|---|---|
| Q1 occupancy | Rock Night 10 sold, Jazz Evening 6, Indie Festival 6, Acoustic Sessions 5 (100 seats each) | Matches the AID report |
| Q2 collections | Gross 6800 / 3900 / 6100 / 5600, refunds 0 / 0 / 800 / 1600, net 6800 / 3900 / 5300 / 4000 (TRY) | Matches the AID report (total 22400 gross, 2400 refunded, 20000 net) |
| Q3 ranking (`DENSE_RANK`) | Rock Night 1, Jazz Evening 2, Indie Festival 2, Acoustic Sessions 3 | Matches the AID report |
| Q4 entry scans | Rock Night 12 attempts (8 valid, 2 duplicate, 1 invalid, 1 too early), Jazz Evening 6 attempts (4 valid, 1 duplicate, 1 wrong concert), the other two concerts 0 | Consistent with the 18 seeded `ScanLogs` rows |
| Q5 delivery by channel | EMAIL 16 attempts, 16 sent; SMS 16 attempts, 11 sent, 4 failed, 1 pending (68.75 %) | Consistent with the 32 seeded `TicketDeliveries` rows |
| Q6 daily collections | 10700 on 2026-12-08, 11700 on 2026-12-12, cumulative 22400 | Cumulative total equals the Q2 gross total |
| Four read-only consistency checks | All returned zero rows | As intended |

The AID report gives expected tables for Q1 to Q3 only; Q4 to Q6 were checked
against the seed totals rather than against a printed table.

## 3. Constraint and error demonstrations (MySQL)

| Test | Statement | Result |
|---|---|---|
| Duplicate key | `INSERT INTO ConcertSeats (concert_id, seat_id, price) VALUES (1, 1, 100);` | `ERROR 1062: Duplicate entry '1-1' for key 'concertseats.uq_concert_seats_pair'` |
| Foreign key | `DELETE FROM Users WHERE user_id = 1;` inside a transaction that was rolled back | `ERROR 1451: Cannot delete or update a parent row: a foreign key constraint fails` |
| Two-seat reservation lock | Session A (connection 317) locked seat 69 with `FOR UPDATE` and an uncommitted hold; Session B (connection 590, the `mysql` client) called `sp_aid_hold_two_seats(3,69,70,...)` | B waited on the lock. After A committed, B failed with `ERROR 1644 (45000): BR-17: one or more seats are unavailable` |
| No partial hold | `v_concert_seat_status` for seats 69, 70, 71 after the failure | 69 `HELD`, 70 `AVAILABLE`, 71 `AVAILABLE` |
| Successful two-seat reservation | `sp_aid_hold_two_seats(3,70,71,...)` | Query OK |
| 500-seat limit | In a transaction, 400 extra seats inserted (total 500), then one more | `ERROR 1644 (45000): Venue capacity is 500 seats`. After `ROLLBACK` the table again held 100 seats |

Note on Workbench: running the whole query file in Workbench 26.10 raised
`MySQL Error 1064` on the `CREATE PROCEDURE` block because Workbench did not
process the `DELIMITER` line. The six queries and the four checks were not
affected. The same file loaded without errors through the `mysql` command line
client, which is how `sp_aid_hold_two_seats` was created for the lock test.

## 4. Application checks (Streamlit) against the same database

These were run in the application with invented test customers
(`Test Musteri`, `test@example.com`, `5551234567`).

| Check | Result |
|---|---|
| Customer page | Two ON_SALE concerts listed, seat counts read from MySQL |
| Mock payment, success | Indie Festival, 3 seats (block B, row A, seats 7, 8, 9), TRY 1,500.00. Three digital tickets with QR codes and a downloadable PDF ticket were produced |
| Automatic delivery | Two `TicketDeliveries` rows (EMAIL and SMS), `SENT`, `triggered_by` empty |
| Admin Resend | One press added two new rows, `SENT`, `triggered_by` = 5 (the admin user) |
| Mock payment, declined | Acoustic Sessions, 2 seats: "Mock payment declined. The order was FAILED and reserved seats were released." |
| Refund eligibility | The Refunds tab listed 95 hours until the event and a 50 % refund for the Indie Festival order, as calculated by the database view |
| Refund flow | Two refunds created as `INITIATED` and completed to `SUCCESS`: `RFN-2026-000003` (TRY 1,200.00) and `RFN-2026-000004` (TRY 750.00, which is 50 % of the TRY 1,500.00 test order). The numbers were assigned by the database trigger and continue the seed's 000001 and 000002. Both orders became `REFUNDED` |
| Admin portal | Concert list and management forms load from MySQL; tabs for Seats and pricing, Orders, Refunds, Ticket deliveries, Staff and Database Diagnostics are present |
| Finance portal | Total revenue 23,900, net revenue 19,550, historical refunds 4,350, 24 tickets sold, 376 available seats, occupancy 6.0 %. These figures are consistent with the seed (22,400 gross, 2,400 refunded) plus the test order and refunds made above |
| Gate staff portal | Entry history is listed from MySQL. Validating the serial of a refunded ticket for the wrong concert returned "Invalid Ticket - Invalid. Entry denied and attempt recorded." |
| Role display | Each portal shows the signed-in role (ADMIN, FINANCE, GATE_STAFF) |

The seed's four staff rows carry placeholder password hashes, so demo staff
accounts were created with `scripts/seed_demo_staff.py`. That script is
hard-coded to port 3307, so it was run with the port overridden to 3306 on this
computer; no repository file was changed.

## 5. Automated tests

`python -m unittest discover -s tests`: 21 tests ran, result OK (about 0.2
seconds, no database writes).

## 6. Not run or not verified

- `tests/mysql_acceptance.py`: not run. It refuses to run unless connected to
  MySQL on port 3307, and this computer's test server is on port 3306.
- Late payment after hold expiry (`LATE_PAYMENT` refund) and the hold-expiry
  event: not tested in this run.
- The Workbench lock test used the `mysql` command line for session B because
  Workbench query tabs share one connection.

## 7. Database state after testing

After the tests above, the database was rebuilt from the test DDL and the seed
(631 rows, as in the AID report) so that it matches the report again. That
rebuild removed the demo staff accounts and all test orders; they are recreated
only when needed for a demonstration.

## 8. Earlier acceptance run (historical, older schema)

On 2026-12-12 an earlier acceptance run reported 16 passing tests against
`concerthub_test_squad18`, an older schema variant without `DocumentSequences`.
Those results are kept only as history and do not prove that the current DDL
passed full live acceptance.

## Safety

Never run the authoritative DDL or the test DDL against a populated or shared
database: both begin with `DROP DATABASE`. The AID seed is synthetic and not
idempotent; run it once, immediately after the DDL.
