"""Opt-in live acceptance checks for the disposable ConcertHub MySQL test schema.

Run with: .venv/bin/python tests/mysql_acceptance.py
This creates identifiable temporary test records and is not the final team seed.
It refuses to run unless connected to MySQL 8 on localhost port 3307 and the
concerthub_test_squad18 schema.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from io import BytesIO
import re
import secrets
import sys
import threading
import unittest
import uuid
from pathlib import Path

import bcrypt
import mysql.connector
from streamlit.testing.v1 import AppTest

PROJECT_ROOT = str(Path(__file__).resolve().parents[1])
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app.database import connection_scope, fetch_all, fetch_one, schema_status, transaction
from app.services import admin, analytics, booking, gate
from app.services.auth import (
    Actor,
    AuthorizationError,
    authenticate,
    create_staff,
    deactivate_staff,
    list_staff,
    require_role,
)
from app.services.tickets import build_ticket_pdf, create_qr_image, decode_qr_image
from app.views.arena import (
    build_arena_seats,
    seat_row_label,
    ticket_category,
)


class LiveMySQLAcceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        state = fetch_one("SELECT VERSION() AS version, @@port AS port, DATABASE() AS db")
        if not state or not str(state["version"]).startswith("8.0."):
            raise RuntimeError(f"Expected MySQL 8.0, got {state!r}")
        if state["port"] != 3307 or state["db"] != "concerthub_test_squad18":
            raise RuntimeError(
                "Refusing acceptance tests outside the isolated 127.0.0.1:3307 "
                "concerthub_test_squad18 database."
            )
        cls.run_id = uuid.uuid4().hex[:8].upper()
        cls.now = datetime.now().replace(microsecond=0)
        cls.event_time = cls.now + timedelta(days=30)
        cls.admin, cls.admin_password = cls._make_actor("ADMIN")
        cls.gate_staff, cls.gate_password = cls._make_actor("GATE_STAFF")
        cls.finance, cls.finance_password = cls._make_actor("FINANCE")
        cls.concert_id = admin.create_concert(
            cls.admin,
            cls._concert_values(f"Acceptance {cls.run_id} Main", "ON_SALE"),
        )
        cls.other_concert_id = admin.create_concert(
            cls.admin,
            cls._concert_values(f"Acceptance {cls.run_id} Other", "ON_SALE", days=32),
        )
        cls.block = f"T{cls.run_id}"
        cls.seat_ids = []
        for seat_no in range(1, 7):
            seat_id = admin.create_seat(
                cls.admin, cls.block, 1, seat_no, seat_no, 1
            )
            admin.add_seat_to_concert(cls.admin, cls.concert_id, seat_id, 50.00)
            cls.seat_ids.append(
                fetch_one(
                    "SELECT concert_seat_id FROM ConcertSeats "
                    "WHERE concert_id=%s AND seat_id=%s",
                    (cls.concert_id, seat_id),
                )["concert_seat_id"]
            )
        cls.other_block = f"X{cls.run_id}"
        other_seat = admin.create_seat(
            cls.admin, cls.other_block, 1, 1, 1, 1
        )
        admin.add_seat_to_concert(cls.admin, cls.other_concert_id, other_seat, 50.00)
        cls.other_concert_seat_id = fetch_one(
            "SELECT concert_seat_id FROM ConcertSeats "
            "WHERE concert_id=%s AND seat_id=%s",
            (cls.other_concert_id, other_seat),
        )["concert_seat_id"]

    @classmethod
    def _make_actor(cls, role):
        password = secrets.token_urlsafe(24)
        email = f"acceptance-{role.lower()}-{cls.run_id}@example.test"
        password_hash = bcrypt.hashpw(
            password.encode("utf-8"), bcrypt.gensalt()
        ).decode("ascii")
        with connection_scope() as connection:
            with transaction(connection):
                cursor = connection.cursor()
                try:
                    cursor.execute(
                        "INSERT INTO Users (full_name, email, password_hash, role) "
                        "VALUES (%s, %s, %s, %s)",
                        (f"Acceptance {role}", email, password_hash, role),
                    )
                    user_id = cursor.lastrowid
                finally:
                    cursor.close()
        actor = Actor(user_id, f"Acceptance {role}", role)
        if authenticate(email, password) != actor:
            raise AssertionError(f"Database login failed for {role}.")
        return actor, password

    @classmethod
    def _concert_values(cls, title, status, days=30):
        event = cls.now + timedelta(days=days)
        return {
            "title": title,
            "description": "Temporary integration-test concert.",
            "event_datetime": event,
            "doors_open_time": event - timedelta(hours=1),
            "sales_start": cls.now - timedelta(days=1),
            "sales_end": event - timedelta(days=1),
            "max_seats_per_order": 6,
            "hold_duration_minutes": 10,
            "refund_policy_text": "Temporary acceptance-test fixture.",
            "status": status,
        }

    def test_01_live_connection_and_all_existing_views(self):
        status = schema_status()
        self.assertTrue(all(status["tables"].values()), status)
        self.assertTrue(all(status["views"].values()), status)
        self.assertEqual(status["event_scheduler"], "ON")
        row = fetch_one(
            "SELECT COUNT(*) AS seat_count FROM v_concert_seat_status "
            "WHERE concert_id=%s",
            (self.concert_id,),
        )
        self.assertEqual(row["seat_count"], 6)
        dashboard_rows = analytics.dashboard_data(self.finance)
        self.assertIn(self.concert_id, [row["concert_id"] for row in dashboard_rows])
        self.assertGreaterEqual(len(dashboard_rows), 2)
        self.assertEqual(
            len(booking.seat_status(self.concert_id)),
            6,
        )
        self.assertIsInstance(analytics.refund_report(self.finance), list)
        print("PASS: MySQL 8 connection, required tables/views, and live view reads")

    def test_02_crud_and_staff_roles(self):
        values = self._concert_values(f"Acceptance {self.run_id} CRUD", "DRAFT")
        concert_id = admin.create_concert(self.admin, values)
        listed = booking.list_concerts()
        self.assertIn(concert_id, [row["concert_id"] for row in listed])
        values["title"] += " Updated"
        admin.update_concert(self.admin, concert_id, values)
        updated = next(row for row in booking.list_concerts()
                       if row["concert_id"] == concert_id)
        self.assertEqual(updated["title"], values["title"])
        admin.delete_concert(self.admin, concert_id)
        self.assertNotIn(
            concert_id,
            [row["concert_id"] for row in booking.list_concerts()],
        )

        before = fetch_one(
            "SELECT price FROM ConcertSeats WHERE concert_seat_id=%s",
            (self.seat_ids[5],),
        )["price"]
        admin.set_seat_price(self.admin, self.seat_ids[5], 65.00)
        after = fetch_one(
            "SELECT price FROM ConcertSeats WHERE concert_seat_id=%s",
            (self.seat_ids[5],),
        )["price"]
        self.assertNotEqual(before, after)

        new_email = f"acceptance-created-{self.run_id}@example.test"
        create_staff(self.admin, "Temporary Gate", new_email,
                     "TrainingOnly-Strong-Password-2026", "GATE_STAFF")
        staff = next(row for row in list_staff(self.admin) if row["email"] == new_email)
        deactivate_staff(self.admin, staff["user_id"])
        inactive = next(row for row in list_staff(self.admin)
                        if row["user_id"] == staff["user_id"])
        self.assertFalse(inactive["is_active"])
        self.assertIsNone(
            authenticate(new_email, "TrainingOnly-Strong-Password-2026")
        )
        print("PASS: concert/seat/staff CREATE, READ, UPDATE, DELETE/archive lifecycle")

    def test_03_real_mysql_error_codes(self):
        def duplicate_seat(cursor):
            cursor.execute(
                "INSERT INTO Seats (block, row_no, seat_no, pos_x, pos_y) "
                "VALUES (%s, 1, 1, 0, 0)",
                (self.block,),
            )

        self._assert_mysql_error(1062, duplicate_seat)

        def foreign_key_restrict(cursor):
            cursor.execute(
                "DELETE FROM Concerts WHERE concert_id=%s",
                (self.concert_id,),
            )

        fk_error = self._assert_mysql_error((1217, 1451), foreign_key_restrict)
        print(f"Observed FK restriction errno: {fk_error} (MySQL 1451/1217 family)")

        def invalid_reference(cursor):
            cursor.execute(
                "INSERT INTO ConcertSeats (concert_id, seat_id, price) "
                "VALUES (%s, 4294967295, 50.00)",
                (self.concert_id,),
            )

        fk_insert_error = self._assert_mysql_error((1216, 1452), invalid_reference)

        def check_violation(cursor):
            cursor.execute(
                "INSERT INTO Seats (block, row_no, seat_no, pos_x, pos_y) "
                "VALUES (%s, 0, 1, 0, 0)",
                (f"C{self.run_id}",),
            )

        self._assert_mysql_error(3819, check_violation)

        def trigger_violation(cursor):
            cursor.execute(
                "INSERT INTO Concerts "
                "(title, event_datetime, doors_open_time, sales_start, sales_end, "
                "created_by) VALUES (%s, %s, %s, %s, %s, %s)",
                (
                    f"Unauthorized {self.run_id}",
                    self.event_time,
                    self.event_time - timedelta(hours=1),
                    self.now - timedelta(days=1),
                    self.event_time - timedelta(days=1),
                    self.gate_staff.user_id,
                ),
            )

        self._assert_mysql_error(1644, trigger_violation)
        print(
            "PASS: real MySQL errors 1062, 3819 and 1644; "
            f"FK restriction/reference returned {fk_error}/{fk_insert_error} "
            "(MySQL 1451/1452 equivalents)"
        )

    def test_04_atomic_group_and_concurrent_reservation(self):
        group_order = booking.reserve_seats(
            self.concert_id, self.seat_ids[:2],
            "Atomic Guest", f"atomic-{self.run_id}@example.test", "+905551234501",
        )
        with self.assertRaisesRegex(ValueError, "already held or sold"):
            booking.reserve_seats(
                self.concert_id, [self.seat_ids[0], self.seat_ids[2]],
                "Conflict Guest", f"conflict-{self.run_id}@example.test",
                "+905551234502",
            )
        third = fetch_one(
            "SELECT seat_status FROM v_concert_seat_status "
            "WHERE concert_seat_id=%s",
            (self.seat_ids[2],),
        )
        self.assertEqual(third["seat_status"], "AVAILABLE")
        self.assertEqual(
            fetch_one(
                "SELECT COUNT(*) AS n FROM Orders WHERE order_id=%s",
                (group_order,),
            )["n"],
            1,
        )
        self.assertEqual(
            booking.process_training_payment(group_order, "FAILURE"),
            "FAILED",
        )

        barrier = threading.Barrier(2)

        def reserve_once(index):
            barrier.wait(timeout=10)
            try:
                order_id = booking.reserve_seats(
                    self.concert_id, [self.seat_ids[2]],
                    f"Concurrent {index}",
                    f"concurrent-{index}-{self.run_id}@example.test",
                    "+90555123451" + str(index),
                )
                return ("reserved", order_id)
            except ValueError as error:
                return ("rejected", str(error))

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(reserve_once, (1, 2)))
        self.assertEqual(sum(result[0] == "reserved" for result in outcomes), 1)
        self.assertEqual(sum(result[0] == "rejected" for result in outcomes), 1)
        winner = next(result[1] for result in outcomes if result[0] == "reserved")
        self.assertEqual(booking.process_training_payment(winner, "FAILURE"), "FAILED")
        print("PASS: atomic group rollback and concurrent same-seat reservation")

    def test_05_failed_payment_and_reservation_timeout(self):
        order_id = booking.reserve_seats(
            self.concert_id, [self.seat_ids[3]],
            "Failed Payment", f"failed-{self.run_id}@example.test", "+905551234503",
        )
        self.assertEqual(booking.prepare_training_payment(order_id), "INITIATED")
        self.assertEqual(booking.process_training_payment(order_id, "FAILURE"), "FAILED")
        failed_order = booking.guest_order(
            order_id, f"failed-{self.run_id}@example.test"
        )
        self.assertEqual(failed_order["tickets"], [])
        self.assertEqual(
            fetch_one(
                "SELECT seat_status FROM v_concert_seat_status "
                "WHERE concert_seat_id=%s",
                (self.seat_ids[3],),
            )["seat_status"],
            "AVAILABLE",
        )

        expired_order = str(uuid.uuid4())
        with connection_scope() as connection:
            with transaction(connection):
                cursor = connection.cursor()
                try:
                    cursor.execute(
                        "INSERT INTO Orders "
                        "(order_id, concert_id, customer_name, customer_email, "
                        "customer_phone, status, created_at) "
                        "VALUES (%s, %s, %s, %s, %s, 'PENDING', "
                        "NOW() - INTERVAL 12 MINUTE)",
                        (
                            expired_order, self.concert_id, "Expired Guest",
                            f"expired-{self.run_id}@example.test", "+905551234504",
                        ),
                    )
                    cursor.execute(
                        "UPDATE ConcertSeats SET hold_order_id=%s "
                        "WHERE concert_seat_id=%s",
                        (expired_order, self.seat_ids[4]),
                    )
                    cursor.execute("CALL sp_expire_stale_orders()")
                    while cursor.nextset():
                        pass
                finally:
                    cursor.close()
        order = fetch_one(
            "SELECT status FROM Orders WHERE order_id=%s", (expired_order,)
        )
        seat = fetch_one(
            "SELECT seat_status FROM v_concert_seat_status "
            "WHERE concert_seat_id=%s",
            (self.seat_ids[4],),
        )
        self.assertEqual(order["status"], "EXPIRED")
        self.assertEqual(seat["seat_status"], "AVAILABLE")
        print("PASS: failed payment releases inventory; MySQL expiry procedure expires holds")

    def test_06_ticket_scan_refund_and_live_analytics(self):
        order_id = booking.reserve_seats(
            self.concert_id, [self.seat_ids[4]],
            "Paid Guest", f"paid-{self.run_id}@example.test", "+905551234505",
        )
        self.assertEqual(booking.prepare_training_payment(order_id), "INITIATED")
        self.assertEqual(booking.process_training_payment(order_id, "SUCCESS"), "PAID")
        order = booking.guest_order(
            order_id, f"paid-{self.run_id}@example.test"
        )
        self.assertEqual(order["order_status"], "PAID")
        self.assertEqual(len(order["tickets"]), 1)
        ticket = order["tickets"][0]
        self.assertEqual(order["event_datetime"], self.event_time)
        self.assertEqual(ticket["block"], self.block)
        self.assertEqual(ticket["row_no"], 1)
        self.assertEqual(ticket["seat_no"], 5)

        qr_buffer = BytesIO()
        create_qr_image(ticket["qr_token"]).save(qr_buffer, format="PNG")
        self.assertEqual(
            decode_qr_image(qr_buffer.getvalue()),
            ticket["qr_token"],
        )
        printable_order = {
            **order,
            "tickets": [
                {
                    **ticket,
                    "row_label": seat_row_label(ticket["row_no"]),
                    "category": ticket_category(ticket["block"]),
                }
            ],
        }
        pdf = build_ticket_pdf(printable_order)
        self.assertTrue(pdf.startswith(b"%PDF-"))
        self.assertEqual(len(re.findall(rb"/Type\s*/Page\b", pdf)), 1)

        early = gate.validate_ticket(
            self.gate_staff, self.concert_id, "SERIAL", ticket["serial_no"]
        )
        self.assertEqual(early["result"], "TOO_EARLY")
        wrong_concert = gate.validate_ticket(
            self.gate_staff, self.other_concert_id, "SERIAL", ticket["serial_no"]
        )
        self.assertEqual(wrong_concert["result"], "WRONG_CONCERT")

        with connection_scope() as connection:
            with transaction(connection):
                cursor = connection.cursor()
                try:
                    cursor.execute(
                        "UPDATE Concerts SET doors_open_time=NOW() - INTERVAL 1 MINUTE "
                        "WHERE concert_id=%s",
                        (self.concert_id,),
                    )
                finally:
                    cursor.close()

        invalid_qr = gate.validate_ticket(
            self.gate_staff, self.concert_id, "QR", "0" * 64
        )
        self.assertEqual(invalid_qr["result"], "INVALID")
        valid = gate.validate_ticket(
            self.gate_staff, self.concert_id, "QR", ticket["qr_token"]
        )
        self.assertEqual(valid["result"], "VALID")
        self._assert_mysql_error(
            1062,
            lambda cursor: cursor.execute(
                "INSERT INTO ScanLogs "
                "(concert_id, ticket_id, scanned_by, input_method, "
                "submitted_value, result) VALUES (%s, %s, %s, 'SERIAL', %s, 'VALID')",
                (
                    self.concert_id, order["tickets"] and fetch_one(
                        "SELECT ticket_id FROM Tickets WHERE serial_no=%s",
                        (ticket["serial_no"],),
                    )["ticket_id"],
                    self.gate_staff.user_id, ticket["serial_no"],
                ),
            ),
        )
        duplicate = gate.validate_ticket(
            self.gate_staff, self.concert_id, "QR", ticket["qr_token"]
        )
        self.assertEqual(duplicate["result"], "ALREADY_USED")

        eligibility = fetch_one(
            "SELECT refund_percent, eligible_amount "
            "FROM v_refund_eligibility WHERE order_id=%s",
            (order_id,),
        )
        self.assertEqual(eligibility["refund_percent"], 100)
        self.assertEqual(float(eligibility["eligible_amount"]), 50.00)
        deliveries = admin.create_training_delivery(
            self.admin, order_id, "EMAIL", f"paid-{self.run_id}@example.test"
        )
        self.assertIsNone(deliveries)
        self.assertTrue(
            any(row["order_id"] == order_id for row in admin.list_deliveries(self.admin))
        )
        admin.create_refund(self.admin, order_id, "CUSTOMER_REQUEST")
        final_order = booking.guest_order(
            order_id, f"paid-{self.run_id}@example.test"
        )
        self.assertEqual(final_order["order_status"], "REFUNDED")

        summary = fetch_one(
            "SELECT gross_revenue, refunded_amount, net_revenue "
            "FROM v_concert_sales_summary WHERE concert_id=%s",
            (self.concert_id,),
        )
        self.assertEqual(float(summary["gross_revenue"]), 50.00)
        self.assertEqual(float(summary["refunded_amount"]), 50.00)
        self.assertEqual(float(summary["net_revenue"]), 0.00)
        self.assertGreaterEqual(
            len(gate.entry_history(self.gate_staff, self.concert_id)), 3
        )
        self.assertTrue(
            any(
                row["result"] == "WRONG_CONCERT"
                for row in gate.entry_history(self.gate_staff, self.other_concert_id)
            )
        )
        print(
            "PASS: paid QR ticket, PDF generation, invalid/valid/duplicate QR scans, "
            "refund policy, delivery queue, live analytics"
        )

    def test_07_refund_policy_tiers(self):
        for days, expected_percent in ((3, 50), (1.5, 0)):
            concert_id = admin.create_concert(
                self.admin,
                self._concert_values(
                    f"Acceptance {self.run_id} Refund {days}",
                    "ON_SALE",
                    days=days,
                ),
            )
            seat_id = admin.create_seat(
                self.admin,
                f"R{self.run_id}{int(days * 10)}",
                1,
                1,
                1,
                1,
            )
            admin.add_seat_to_concert(self.admin, concert_id, seat_id, 50.00)
            concert_seat_id = fetch_one(
                "SELECT concert_seat_id FROM ConcertSeats "
                "WHERE concert_id=%s AND seat_id=%s",
                (concert_id, seat_id),
            )["concert_seat_id"]
            order_id = booking.reserve_seats(
                concert_id,
                [concert_seat_id],
                "Refund Tier Guest",
                f"refund-{int(days * 10)}-{self.run_id}@example.test",
                "+905551234506",
            )
            booking.prepare_training_payment(order_id)
            self.assertEqual(
                booking.process_training_payment(order_id, "SUCCESS"), "PAID"
            )
            eligibility = fetch_one(
                "SELECT refund_percent, eligible_amount "
                "FROM v_refund_eligibility WHERE order_id=%s",
                (order_id,),
            )
            self.assertEqual(eligibility["refund_percent"], expected_percent)
            if expected_percent == 50:
                self.assertEqual(float(eligibility["eligible_amount"]), 25.00)
                admin.create_refund(self.admin, order_id, "CUSTOMER_REQUEST")
                refund = fetch_one(
                    "SELECT r.amount FROM Refunds r JOIN Payments p "
                    "ON p.payment_id=r.payment_id WHERE p.order_id=%s "
                    "AND r.status='SUCCESS'",
                    (order_id,),
                )
                self.assertEqual(float(refund["amount"]), 25.00)
            else:
                self.assertEqual(float(eligibility["eligible_amount"]), 0.00)
                with self.assertRaisesRegex(ValueError, "not currently eligible"):
                    admin.create_refund(self.admin, order_id, "CUSTOMER_REQUEST")
        print("PASS: live refund view and 50% / 0% refund policy tiers")

    def test_08_application_authorization(self):
        with self.assertRaises(AuthorizationError):
            require_role(self.gate_staff, "ADMIN")
        with self.assertRaises(AuthorizationError):
            analytics.dashboard_data(self.gate_staff)
        self.assertEqual(
            authenticate(
                f"acceptance-admin-{self.run_id}@example.test",
                self.admin_password,
            ),
            self.admin,
        )
        print("PASS: database staff authentication and service-layer role enforcement")

    def test_09_guest_discovery_excludes_acceptance_fixtures(self):
        public_concerts = booking.list_public_concerts()
        self.assertTrue(
            all(not row["title"].startswith("Acceptance ") for row in public_concerts)
        )
        self.assertTrue(
            any(row["title"].startswith("[DEMO] ") for row in public_concerts),
            "Run sql/demo_data.sql before verifying the public demo inventory.",
        )
        for concert in public_concerts:
            inventory = booking.seat_status(concert["concert_id"])
            available = [
                seat for seat in inventory
                if seat["seat_status"] == "AVAILABLE"
            ]
            self.assertEqual(concert["available_seats"], len(available))
            expected_price = min(
                (seat["price"] for seat in available),
                default=None,
            )
            self.assertEqual(concert["starting_price"], expected_price)
        print("PASS: public discovery shows demo concerts and excludes acceptance fixtures")

    def test_14_customer_home_renders_live_events(self):
        app = AppTest.from_file(
            str(Path(PROJECT_ROOT) / "app" / "app.py"),
            default_timeout=60,
        )
        app.run()
        self.assertFalse(
            app.exception,
            f"Customer home raised: "
            f"{app.exception[0].message if app.exception else ''}",
        )
        markdown = "\n".join(element.value for element in app.markdown)
        self.assertIn("Discover Your Next Live Experience", markdown)
        self.assertIn("Upcoming Concerts", markdown)
        self.assertTrue(
            any(button.label == "Buy Ticket" for button in app.button)
        )
        print("PASS: premium customer home renders live MySQL event cards")

    def test_10_staff_portals_render_with_role_gating(self):
        app_path = str(Path(PROJECT_ROOT) / "app" / "app.py")
        portal_cases = (
            (self.admin, "Admin portal", "Administration"),
            (self.finance, "Finance portal", "Finance portal"),
            (self.gate_staff, "Gate staff portal", "Gate staff portal"),
        )
        for actor, page, expected_title in portal_cases:
            with self.subTest(role=actor.role):
                app = AppTest.from_file(app_path, default_timeout=60)
                app.session_state["staff_actor"] = {
                    "user_id": actor.user_id,
                    "full_name": actor.full_name,
                    "role": actor.role,
                }
                app.run()
                next(
                    button for button in app.button
                    if button.key == f"nav-{page.lower().replace(' ', '-')}"
                ).click().run()
                self.assertFalse(
                    app.exception,
                    f"{actor.role} portal raised: "
                    f"{app.exception[0].message if app.exception else ''}",
                )
                self.assertTrue(
                    any(element.value == expected_title for element in app.title)
                )
                diagnostics_visible = any(
                    element.value == "Database Diagnostics"
                    for element in app.subheader
                )
                self.assertEqual(diagnostics_visible, actor.role == "ADMIN")
                if actor.role == "GATE_STAFF":
                    for mode in ("Camera QR", "Upload QR image"):
                        with self.subTest(scan_mode=mode):
                            mode_radio = next(
                                widget
                                for widget in app.radio
                                if widget.label == "Ticket validation method"
                            )
                            mode_radio.set_value(mode).run()
                            self.assertFalse(
                                app.exception,
                                f"{mode} scanner raised: "
                                f"{app.exception[0].message if app.exception else ''}",
                            )
        print(
            "PASS: all staff portals render; camera/upload scanner modes load; "
            "diagnostics are ADMIN-only"
        )

    def test_11_admin_crud_forms_write_to_mysql(self):
        app = AppTest.from_file(
            str(Path(PROJECT_ROOT) / "app" / "app.py"),
            default_timeout=60,
        )
        app.session_state["staff_actor"] = {
            "user_id": self.admin.user_id,
            "full_name": self.admin.full_name,
            "role": self.admin.role,
        }
        app.run()
        next(
            button for button in app.button if button.key == "nav-admin-portal"
        ).click().run()
        self.assertFalse(app.exception)

        title = f"Acceptance UI {self.run_id}"
        updated_title = f"{title} Updated"
        concert_id = None
        try:
            app.text_input[0].set_value(title)
            next(
                widget for widget in app.button
                if widget.key == "FormSubmitter:new_concert-Save concert"
            ).click().run()
            concert = fetch_one(
                "SELECT concert_id, title FROM Concerts WHERE title=%s",
                (title,),
            )
            self.assertIsNotNone(
                concert, "The Admin CREATE form did not write the concert."
            )
            concert_id = concert["concert_id"]

            app.run()
            concert_selector = next(
                widget for widget in app.selectbox
                if widget.label == "Select concert to edit or archive"
            )
            concert_selector.set_value(
                next(
                    row for row in booking.list_concerts()
                    if row["concert_id"] == concert_id
                )
            ).run()
            title_fields = [widget for widget in app.text_input if widget.label == "Title"]
            title_fields[1].set_value(updated_title)
            next(
                widget for widget in app.button
                if widget.key == f"FormSubmitter:edit_{concert_id}-Save concert"
            ).click().run()
            self.assertEqual(
                fetch_one(
                    "SELECT title FROM Concerts WHERE concert_id=%s",
                    (concert_id,),
                )["title"],
                updated_title,
            )

            app.run()
            next(
                widget for widget in app.selectbox
                if widget.label == "Select concert to edit or archive"
            ).set_value(
                next(
                    row for row in booking.list_concerts()
                    if row["concert_id"] == concert_id
                )
            ).run()
            next(
                widget for widget in app.button
                if widget.label == "Delete concert (only when no dependent records exist)"
            ).click().run()
            self.assertIsNone(
                fetch_one(
                    "SELECT concert_id FROM Concerts WHERE concert_id=%s",
                    (concert_id,),
                ),
                "The Admin DELETE form did not remove the test-only empty concert.",
            )
        finally:
            if concert_id is None:
                leftover = fetch_one(
                    "SELECT concert_id FROM Concerts WHERE title=%s", (title,)
                )
                concert_id = leftover["concert_id"] if leftover else None
            if concert_id is not None and fetch_one(
                "SELECT concert_id FROM Concerts WHERE concert_id=%s",
                (concert_id,),
            ):
                admin.delete_concert(self.admin, concert_id)
        print("PASS: Admin UI CREATE, READ, UPDATE, DELETE forms changed live MySQL")

    def test_12_finance_refresh_reads_current_view_values(self):
        demo_concert = fetch_one(
            "SELECT concert_id FROM Concerts "
            "WHERE title='[DEMO] Midnight Skyline Live in Istanbul'"
        )
        self.assertIsNotNone(demo_concert, "Run sql/demo_data.sql before this test.")
        seat = fetch_one(
            "SELECT cs.concert_seat_id, v.seat_status "
            "FROM ConcertSeats cs "
            "JOIN Seats s ON s.seat_id=cs.seat_id "
            "JOIN v_concert_seat_status v "
            "ON v.concert_seat_id=cs.concert_seat_id "
            "WHERE cs.concert_id=%s AND s.block='DEMO-A-BALC' "
            "AND v.seat_status='AVAILABLE' ORDER BY cs.concert_seat_id LIMIT 1",
            (demo_concert["concert_id"],),
        )
        self.assertIsNotNone(seat, "A free demo balcony seat is required for refresh validation.")

        app = AppTest.from_file(
            str(Path(PROJECT_ROOT) / "app" / "app.py"),
            default_timeout=60,
        )
        app.session_state["staff_actor"] = {
            "user_id": self.finance.user_id,
            "full_name": self.finance.full_name,
            "role": self.finance.role,
        }
        app.run()
        next(
            button for button in app.button if button.key == "nav-finance-portal"
        ).click().run()
        available_metric = lambda: int(
            next(metric.value for metric in app.metric if metric.label == "Available Seats")
        )
        before = available_metric()
        try:
            admin.set_seat_active(self.admin, seat["concert_seat_id"], False)
            next(
                widget for widget in app.button
                if widget.label == "Refresh live data"
            ).click().run()
            self.assertEqual(available_metric(), before - 1)
        finally:
            admin.set_seat_active(self.admin, seat["concert_seat_id"], True)
        print("PASS: Finance refresh reflects a live MySQL view update and seat restoration")

    def test_13_svg_arena_renders_live_mysql_inventory(self):
        concert = fetch_one(
            "SELECT concert_id FROM Concerts "
            "WHERE title='[DEMO] Midnight Skyline Live in Istanbul'"
        )
        self.assertIsNotNone(concert)
        concert_id = concert["concert_id"]
        live_seats = booking.seat_status(concert_id)
        positions, unplaced = build_arena_seats(live_seats)
        placed = [seat for seat in positions if seat["seat_id"] is not None]
        self.assertEqual(len(positions), 500)
        self.assertEqual(
            {seat["seat_id"] for seat in placed},
            {int(seat["concert_seat_id"]) for seat in live_seats},
        )
        self.assertEqual(unplaced, [])
        self.assertTrue(
            all(
                next(
                    position for position in placed
                    if position["seat_id"] == int(seat["concert_seat_id"])
                )["status"] == seat["seat_status"]
                for seat in live_seats
            )
        )
        orders_before = fetch_one("SELECT COUNT(*) AS n FROM Orders")["n"]

        app = AppTest.from_file(
            str(Path(PROJECT_ROOT) / "app" / "app.py"),
            default_timeout=60,
        )
        app.run()
        next(
            widget for widget in app.button
            if widget.key == f"buy-ticket-{concert_id}"
        ).click().run()
        self.assertEqual(app.session_state[f"arena-selected-seats-{concert_id}"], [])
        self.assertTrue(
            any("500-seat arena" in caption.value for caption in app.caption)
        )
        self.assertFalse(app.exception)
        self.assertEqual(fetch_one("SELECT COUNT(*) AS n FROM Orders")["n"], orders_before)
        print(
            "PASS: SVG arena renders 500 positions and all live MySQL seats "
            "with their database status without creating an order"
        )

    def _obsolete_arena_button_test(self):
        concert = fetch_one(
            "SELECT concert_id FROM Concerts "
            "WHERE title='[DEMO] Midnight Skyline Live in Istanbul'"
        )
        self.assertIsNotNone(concert)
        concert_id = concert["concert_id"]
        available = [
            seat for seat in booking.seat_status(concert_id)
            if seat["seat_status"] == "AVAILABLE"
            and seat["block"] in ("DEMO-A-VIP", "DEMO-A-ORCH")
        ]
        if len(available) < 7:
            self.skipTest("Seven real available VIP/Orchestra seats are required.")
        selected = available[:7]
        orders_before = fetch_one("SELECT COUNT(*) AS n FROM Orders")["n"]

        app = AppTest.from_file(
            str(Path(PROJECT_ROOT) / "app" / "app.py"),
            default_timeout=60,
        )
        app.run()
        next(widget for widget in app.selectbox if widget.label == "Concert") \
            .set_value(concert_id).run()

        def click(key):
            next(widget for widget in app.button if widget.key == key).click().run()

        current_block = None
        for seat in selected:
            block = seat["block"]
            if block != current_block:
                slot = "001" if block == "DEMO-A-VIP" else "004"
                click(f"arena-slot-{concert_id}-{slot}")
                current_block = block
            click(f"arena-seat-{concert_id}-{seat['concert_seat_id']}")

        selection_key = f"arena-selected-seats-{concert_id}"
        self.assertEqual(
            app.session_state[selection_key],
            sorted(int(seat["concert_seat_id"]) for seat in selected[:6]),
        )
        self.assertTrue(
            any(
                "at most 6 seats" in warning.value
                for warning in app.warning
            ),
            "The 7th seat should be rejected with a user-facing limit message.",
        )
        first_seat = selected[0]
        first_slot = "001" if first_seat["block"] == "DEMO-A-VIP" else "004"
        click(f"arena-slot-{concert_id}-{first_slot}")
        click(f"arena-seat-{concert_id}-{first_seat['concert_seat_id']}")
        self.assertEqual(
            app.session_state[selection_key],
            sorted(int(seat["concert_seat_id"]) for seat in selected[1:6]),
            "Clicking an already-selected seat should remove it from the summary.",
        )
        summary = "\n".join(element.value for element in app.markdown)
        self.assertIn("Selected Blocks", summary)
        self.assertIn("Selected Seats", summary)
        self.assertIn("Total Amount", summary)
        self.assertEqual(fetch_one("SELECT COUNT(*) AS n FROM Orders")["n"], orders_before)
        self.assertTrue(
            all(
                fetch_one(
                    "SELECT seat_status FROM v_concert_seat_status "
                    "WHERE concert_seat_id=%s",
                    (seat["concert_seat_id"],),
                )["seat_status"] == "AVAILABLE"
                for seat in selected
            )
        )
        print(
            "PASS: arena uses live MySQL blocks/seats, toggles selections, "
            "keeps cross-block choices, enforces six tickets, and creates no "
            "order before checkout"
        )

    def _assert_mysql_error(self, expected, operation):
        actual = None
        try:
            with connection_scope() as connection:
                with transaction(connection):
                    cursor = connection.cursor()
                    try:
                        operation(cursor)
                    finally:
                        cursor.close()
        except mysql.connector.Error as error:
            actual = error.errno
        allowed = expected if isinstance(expected, tuple) else (expected,)
        self.assertIn(actual, allowed, f"Expected MySQL errno {allowed}, got {actual}")
        return actual


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(LiveMySQLAcceptance)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
