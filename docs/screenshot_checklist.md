# CED Evidence Screenshot Checklist

This is a capture plan, not a record of images already taken. Label all
screenshots and captions as **test data** until real production data is
available. Do not expose `.env`, passwords, customer contact details, QR
tokens, full ticket serials, or unmasked personal information.

Use only a DBA-provisioned, isolated database matching the authoritative
`sql/01_schema_ddl.sql`. The currently available test database uses an older
schema and cannot be treated as evidence for the final DDL or AID seed.

| # | Screenshot to capture | Evidence shown | Current state |
|---|---|---|---|
| 1 | Customer concert discovery | `[DEMO]` concerts and the customer-facing inventory page; no database diagnostics or acceptance fixtures | Browser-inspected; image not saved |
| 2 | Customer arena map | Single arena with stage, front/middle sections, side/rear stands, gray unmapped positions, live status legend, and compact selection summary | Browser-inspected after redesign; image not saved |
| 3 | Guest reservation / confirmation | Reservation countdown, ConcertHub Pay – Test Mode, successful payment, QR ticket display, and PDF download; clearly label payment as simulated | Not captured |
| 4 | ADMIN concert and seat management | Concert management and interactive multi-seat shared pricing, with configured MySQL inventory | Not captured |
| 5 | ADMIN Database Diagnostics | MySQL version/schema/object checks visible to ADMIN | AppTest role gating passed; browser image not saved |
| 6 | FINANCE dashboard | Live KPIs, revenue, occupancy, and refund reporting sourced from MySQL views, with a test-data notice | Not captured against the latest DDL |
| 7 | ADMIN refund management | Eligibility from `v_refund_eligibility`, refund initiation/completion, refund history, and the `LATE_PAYMENT` path | Not captured against the latest DDL |
| 8 | ADMIN ticket delivery | Simulated `TicketDeliveries` history and **Resend** appending a new attempt; no real delivery claim | Not captured against the latest DDL |
| 9 | GATE_STAFF scan and history | Access result and entry history using a redacted test ticket identifier | Not captured against the latest DDL |
| 10 | MySQL Workbench connection | Successful connection to the separately provisioned isolated test database and `SELECT VERSION(), @@port, DATABASE()` output | Not verified |
| 11 | Mock payment page | ConcertHub Pay – Test Mode with no card-data fields | Not captured |
| 12 | Post-payment receipt and simulation message | `receipt_no` and the payment simulation message after successful mock payment | Not captured |
| 13 | ADMIN ticket delivery resend | Admin **Resend** screen showing a new delivery attempt | Not captured |
| 14 | ADMIN refund management | Refund screen showing the refund workflow and database-generated `refund_no` | Not captured |
| 15 | Database error messages | User-friendly messages for MySQL errors 1062 and 1451 | Not captured |
| 16 | Test result evidence | Actual latest-schema acceptance runner output, clearly separating passed tests from unrun tests | Live acceptance is pending |

Before submission, save only sanitized screenshots in the report evidence
location approved by the team. Do not represent an AppTest render as a browser
screenshot or simulated payment/delivery as a real provider transaction.
