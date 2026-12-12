# CED Evidence Screenshot Checklist

This is a capture plan, not a record of images already taken. No screenshots
are currently saved in the project. The customer page and Finance dashboard
were inspected in a browser; ADMIN, FINANCE, and GATE_STAFF portal rendering
was verified with Streamlit AppTest. The Workbench GUI connection remains
unverified.

Use the isolated `concerthub_test_squad18` database. Label screenshots and
captions as **test data**. Do not expose `.env`, passwords, customer contact
details, QR tokens, full ticket serials, or unmasked personal information.

| # | Screenshot to capture | Evidence shown | Current state |
|---|---|---|---|
| 1 | Customer concert discovery | `[DEMO]` concerts and the customer-facing inventory page; no database diagnostics or acceptance fixtures | Browser-inspected; image not saved |
| 2 | Customer arena map | Single arena with stage, front/middle sections, side/rear stands, gray unmapped positions, live status legend, and compact selection summary | Browser-inspected after redesign; image not saved |
| 3 | Guest reservation / confirmation | Reservation countdown and training payment/ticket result; use test contact data and label payment as simulated | Not captured |
| 4 | ADMIN concert and seat management | Four target concerts, clickable section labels for shared pricing, and individual-seat pricing; acceptance history remains accessible in Orders/Gate | Block-selection screenshot not captured |
| 5 | ADMIN Database Diagnostics | MySQL version/schema/object checks visible to ADMIN | AppTest role gating passed; browser image not saved |
| 6 | FINANCE dashboard | Live KPIs, revenue-by-concert and seat-occupancy charts, with test-data notice | Browser-inspected; image not saved |
| 7 | FINANCE live revenue data | Sales report and historical refund KPI sourced from MySQL views; no refund processing/report section | Portal render tested; image not saved |
| 8 | GATE_STAFF scan and history | Validation result and entry history using a redacted test ticket identifier | Portal render and live scan flow tested; image not saved |
| 9 | MySQL Workbench connection | Successful test connection and `SELECT VERSION(), @@port, DATABASE()` output | GUI profile/connection not yet completed |
| 10 | Test result evidence | Actual acceptance runner output and the exact FK errno variance (1217/1216 observed; 1451/1452 not observed) | Results documented; terminal image not saved |

Before submission, save only sanitized screenshots in the report evidence
location approved by the team. Do not represent an AppTest render as a browser
screenshot or a simulated provider flow as a real payment or delivery.
