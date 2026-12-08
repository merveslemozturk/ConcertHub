# ConcertHub Schema Coordination Items

These items are observations from `sql/01_schema_ddl.sql`,
`DD_schema_changes.md`, and the Business Owner report. This file records
questions for the Database Designer / Business Owner; it does not change the
schema or claim that a design decision has been approved.

| Priority | Finding | Coordination needed |
|---|---|---|
| High | No masked customer-data views are defined. `v_order_summary` exposes raw `customer_name` and `customer_email`. | Specify approved masked views and least-privilege grants before exposing customer reports to non-admin roles. |
| High | No gapless sequential document-number tables or allocation procedure are defined. Ticket serials are random, and `AUTO_INCREMENT` is not gapless. | Database Designer to approve document scope, numbering series, rollback/concurrency behavior, and retention requirements. |
| High | One active/successful refund per payment is enforced by `Refunds.active_payment_key`. A partial successful refund changes an order to `REFUNDED`, preventing a later cancellation refund for the remainder. | Define whether partial refunds are allowed and how cancellation refunds of the unpaid remainder should be represented. |
| Medium | The 500-seat venue cap is not a DDL constraint. The application checks it when assigning a seat, but direct SQL writes can exceed it. | Confirm whether 500 is a strict venue-wide database invariant and, if so, add an approved database-level enforcement design. |
| Medium | `Seats` stores `block`, `row_no`, `seat_no`, `pos_x`, and `pos_y`, but no defined block-to-zone mapping or authoritative stage-facing/side/rear layout. `ConcertSeats` stores price per assigned seat but has no separate ticket-category field. | Define how blocks map to sections 001–006, side and rear tribunes; document the meaning and orientation of `pos_x`/`pos_y`; and decide whether category is encoded in `block` or needs a separate schema field. The SVG UI currently infers placement from exact numeric block names or recognizable demo category suffixes: demo A/B/C VIP map to 001–003, Orchestra to 004–006, and Balcony to B1–B3. These placements are illustrative, unmatched blocks are not selectable, and no DDL change was made. Review `sql/proposed_arena_500_seat_seed.sql` before any execution: its visual block/category mapping and prices are proposals, not approved physical venue data. |
| Medium | `ConcertSeats.price` permits zero, but `Payments.amount` must be greater than zero. An order containing only zero-priced seats cannot complete the payment lifecycle. | Confirm whether free admission is in scope and specify its payment/ticket lifecycle. |
| Medium | The report describes a late successful payment after an order expires as refundable. The current schema has `LATE_PAYMENT`, but the exact late-payment states and accepted operational workflow should be confirmed against `trg_refunds_bi`. | Confirm allowed payment/order transitions and the required refund path before treating late-payment handling as production-verified. |
| Low | Schema DDL creates an expiry event, but event execution depends on the MySQL event scheduler being enabled. | DBA to confirm scheduler status and permissions in the approved test/production environments. |

## Safety note

The supplied source DDL begins with `DROP DATABASE IF EXISTS concerthub`.
Never execute that source file against a shared or existing database. The
application and test setup must use a separately named, empty test schema.
No database changes have been performed as part of this inventory.
