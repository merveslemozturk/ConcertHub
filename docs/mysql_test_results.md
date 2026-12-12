# MySQL Test Results

## Verified on 2026-12-13

The authoritative DDL remains `sql/01_schema_ddl.sql`; the isolated target
was successfully created and seeded using `sql/01_schema_ddl_test.sql` and
`sql/02_data_seed_aid100.sql` on local MySQL 8.0.46.

| Area | Verified result |
|---|---|
| Seed row counts | Users 4; Concerts 4; Seats 100; ConcertSeats 400; Orders 20; Payments 18; Refunds 2; Tickets 31; TicketDeliveries 32; ScanLogs 18; DocumentSequences 2; **total 631**, matching the AID report |
| Order states | 14 PAID; 2 REFUNDED; 2 FAILED; 1 EXPIRED; 1 PENDING |
| Application home page | App opened and showed two ON_SALE concerts with 94 available seats |
| Successful mock payment | Acoustic Sessions, block B, row E, seat 6; TRY 500; “Payment successful (simulation)” appeared with a QR-code ticket and PDF download button |
| Empty MySQL password | The app rejects an empty `MYSQL_PASSWORD` and displays “Live ticketing is temporarily unavailable” |

The four staff accounts in the AID seed have placeholder password hashes and
cannot sign in. `scripts/seed_demo_staff.py` accepts only
`127.0.0.1:3307`.

## Not yet verified

- Declined mock payment.
- `receipt_no` generation and `SENT` `TicketDeliveries` row contents.
- Admin **Resend** and refund flows.
- Staff sign-in with usable credentials.
- The six supplied business queries and comparison with the AID report.
- Reservation concurrency and the 500-seat limit test.
- User-facing 1062 and 1451 error-message demos.
- Unit tests.
- MySQL Workbench connection/profile.

## Historical acceptance run — older schema

The following is retained as historical evidence only. On 2026-12-12, a
previous acceptance run reported 16 passing tests against
`concerthub_test_squad18`, which did not contain `DocumentSequences` and is
not the current authoritative-schema test target. Those results do not prove
the current DDL or AID package has passed live MySQL testing.

An earlier attempt to provision `concerthub_lab3_test` was denied with MySQL
error 1044. That provisioning issue was resolved for the separate local
MySQL 8.0.46 target verified above; the older `concerthub_test_squad18` results
remain historical only.

That older run covered connectivity and views, service CRUD, staff roles,
reservation locking, mock payment and ticket paths, gate scans, analytics,
and Streamlit portal rendering. The exact foreign-key error codes returned by
that server were 1217/1216 rather than the specifically requested 1451/1452.
This historical difference must not be reported as a verified latest-schema
acceptance result.

## Safe test reminders

Never run the authoritative DDL or the fixed AID seed against a populated or
shared database. The source DDL begins with `DROP DATABASE`; the AID seed is
synthetic and not idempotent.
