# ConcertHub - DD Notes for Lab 3

Companion to `01_schema_ddl.sql`. Section A can be pasted into the report's
**Schema Evolution Log**. Section B is for the AID (seed data) and CED (app).

## A. Schema Evolution Log (Lab 2 -> Lab 3)

| # | Change | Why |
|---|--------|-----|
| 1 | All surrogate keys and integer columns standardized to `INT UNSIGNED` (Assignment 1 used `BIGINT`/`TINYINT`/`SMALLINT`, the Lab 2 ERD used `INT`). | An FK column must have exactly the same type as the column it references; mixed types make FK creation fail. A 500-seat venue never needs `BIGINT`. |
| 2 | Table names unified to PascalCase (`ConcertSeats`, `Tickets`...). | Assignment 1's view and transaction used `concert_seats` / `tickets`, which are different tables from `ConcertSeats` / `Tickets`. |
| 3 | **Orders - Payments is now 1:1** (`UNIQUE Payments.order_id`). Cardinality fixed from "1 : 1..N" to "1 : 0..1". | A failed payment moves the order to FAILED, a terminal state (BR-04, BR-09), so a retry is always a new order: one order never has two payments. A new PENDING order has no payment yet, so the payment side is optional. This also gives the schema its 1:1 relationship. |
| 4 | **`Refunds.order_id` removed.** | `refund_id -> payment_id -> order_id`: storing `order_id` in Refunds was a transitive dependency (3NF violation) and could disagree with the payment's order. The order is reached by joining Payments. |
| 5 | `Refunds.reason` gains `LATE_PAYMENT`; new generated column `Refunds.active_payment_key` (UNIQUE). | AID edge case S3 (payment succeeds after the hold expired) needed a refund reason. The generated key allows only one INITIATED/SUCCESS refund per payment (no double refunds) while failed attempts can be retried. |
| 6 | `v_concert_seat_status` corrected. | The Assignment 1 version showed a seat as AVAILABLE when its order was PAID but tickets were not issued yet, and as AVAILABLE when a PENDING hold had expired but was not swept yet; both seats were in fact still blocked. Now PAID = SOLD, PENDING = HELD (with `hold_expires_at`). |
| 7 | Triggers added for the rules the ERD could not enforce (see table below). | Lab 2 "Missing Rules Report" listed BR-02, BR-06, BR-11 as needing DDL-stage enforcement. |
| 8 | Conger views added: `v_order_summary`, `v_refund_eligibility`, `v_concert_sales_summary`. | Order total, hold expiry, refund amount, occupancy and revenue are computed, never stored. |
| 9 | Hold sweeper: `sp_expire_stale_orders()` + event `ev_expire_stale_orders` (every minute). | Implements the "background hold-expiration worker" (BR-03/BR-04) inside the database. |
| 10 | Extra CHECKs: email/phone format, currency code, ticket serial format `CH-YYYY-XXXXX` (BR-16), 64-char hex QR token, `sales_end < event_datetime`, SENT needs `sent_at`, FAILED needs `error_message`. | Reject malformed data at the storage layer. |

### Business rule -> trigger map

| Rule | Trigger / object |
|------|------------------|
| BR-01 seat uniqueness | `UNIQUE Tickets.active_seat_key`, `trg_concert_seats_bu` (no stealing a hold), `trg_tickets_bi` |
| BR-02 seat limit | `trg_concert_seats_bu` counts the order's held seats vs `max_seats_per_order` |
| BR-03 / BR-04 hold & timeout | `sp_expire_stale_orders` + event, `trg_orders_au` frees seats |
| BR-05 payment verification | `trg_orders_bu` (PAID needs SUCCESS payment), `trg_payments_bi` (amount = held total), `trg_tickets_bi` (ticket only for PAID) |
| BR-06 sales window | `trg_orders_bi` |
| BR-08 refund policy | `trg_refunds_bi` (percent limit), `trg_refunds_au`, `v_refund_eligibility` |
| BR-09 status flow | `trg_orders_bu` |
| BR-10 single entry | `UNIQUE ScanLogs.valid_ticket_id`, `trg_scan_logs_bu/bd` (immutable) |
| BR-11 entry time & concert | `trg_scan_logs_bi` |
| BR-12 roles | `trg_concerts_bi`, `trg_refunds_bi`, `trg_ticket_deliveries_bi`, `trg_scan_logs_bi` |
| BR-13 no delete | FK `ON DELETE RESTRICT`, `trg_concerts_bd`, `trg_concerts_bu` |
| BR-14 price lock | `trg_concert_seats_bu`, `trg_tickets_bi`, `trg_tickets_bu` |
| BR-15 delivery | `trg_ticket_deliveries_bi` |

## B. Notes for the seed script and the application

The triggers enforce the real lifecycle, so `02_data_seed.sql` has to follow it.
For each sold order:

1. `Users`: insert at least one ADMIN, one GATE_STAFF, one FINANCE.
2. `Concerts`: `created_by` = an ADMIN. To seed **past** sales, insert the concert
   as `ON_SALE`, insert its orders, then `UPDATE` it to `CLOSED`.
3. `Seats`, then `ConcertSeats` with `hold_order_id` NULL.
4. `Orders` with status `PENDING` and an explicit `created_at` inside
   `[sales_start, sales_end)`.
5. `UPDATE ConcertSeats SET hold_order_id = <order>` (max `max_seats_per_order` seats).
6. `Payments` with status `INITIATED`, `amount` = sum of the held seat prices.
7. `UPDATE Payments` -> `SUCCESS` (with `external_payment_id`, `completed_at`).
8. `UPDATE Orders` -> `PAID`.
9. `Tickets`: `price_paid` = seat price, serial like `CH-2026-X8K92`,
   `qr_token` = 64 hex chars (e.g. `SHA2(UUID(), 256)`).
10. `TicketDeliveries`, then `ScanLogs` (scanner = GATE_STAFF,
    VALID scans need `scanned_at >= doors_open_time`).
11. Refund: insert `INITIATED` refund (by an ADMIN; `created_at` decides the
    BR-08 percentage), then `UPDATE` it to `SUCCESS` with `completed_at`; the
    order becomes REFUNDED automatically.

Failed/expired orders: steps 4-5 (and optionally 6 + FAILURE), then
`UPDATE Orders` -> `FAILED` / `EXPIRED`.

Errors the app should catch: **1062** duplicate (e.g. same seat sold twice,
second VALID scan -> log it as `ALREADY_USED`), **1451/1452** FK, **3819**
CHECK violation, **1644** trigger rule (message starts with the BR number).
