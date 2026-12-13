"""Guest reservations, mock payments, and ticket confirmation."""

import hashlib
import secrets
import time
import uuid
from datetime import timedelta
from typing import Any

from mysql.connector import Error as MySQLError

from app.database import connection_scope, fetch_all, fetch_one, transaction

SERIAL_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def list_concerts(*, include_acceptance: bool = True) -> list[dict[str, Any]]:
    return fetch_all(
        "SELECT concert_id, title, description, event_datetime, doors_open_time, "
        "sales_start, sales_end, max_seats_per_order, hold_duration_minutes, "
        "refund_policy_text, status FROM Concerts "
        + ("" if include_acceptance else "WHERE title NOT LIKE 'Acceptance %' ")
        + "ORDER BY event_datetime"
    )


def list_public_concerts() -> list[dict[str, Any]]:
    return fetch_all(
        "SELECT concert.concert_id, concert.title, concert.description, "
        "concert.event_datetime, concert.doors_open_time, concert.sales_start, "
        "concert.sales_end, concert.max_seats_per_order, "
        "concert.hold_duration_minutes, concert.refund_policy_text, concert.status, "
        "(SELECT MIN(seat_status.price) FROM v_concert_seat_status AS seat_status "
        "WHERE seat_status.concert_id = concert.concert_id "
        "AND seat_status.seat_status = 'AVAILABLE') AS starting_price, "
        "(SELECT COUNT(*) FROM v_concert_seat_status AS seat_status "
        "WHERE seat_status.concert_id = concert.concert_id "
        "AND seat_status.seat_status = 'AVAILABLE') AS available_seats "
        "FROM Concerts AS concert "
        "WHERE concert.title NOT LIKE 'Acceptance %' "
        "AND concert.event_datetime >= NOW() "
        "AND concert.status = 'ON_SALE' "
        "ORDER BY concert.event_datetime"
    )


def seat_status(concert_id: int) -> list[dict[str, Any]]:
    return fetch_all(
        "SELECT concert_seat_id, block, row_no, seat_no, pos_x, pos_y, price, "
        "seat_status, hold_expires_at FROM v_concert_seat_status "
        "WHERE concert_id = %s ORDER BY block, row_no, seat_no",
        (concert_id,),
    )


def hold_seconds_remaining(order_id: str, email: str) -> int | None:
    row = fetch_one(
        "SELECT GREATEST(TIMESTAMPDIFF(SECOND, NOW(), hold_expires_at), 0) "
        "AS seconds_remaining FROM v_order_summary "
        "WHERE order_id=%s AND customer_email=%s AND order_status='PENDING'",
        (order_id, email),
    )
    return int(row["seconds_remaining"]) if row else None


def reserve_seats(
    concert_id: int, concert_seat_ids: list[int], name: str, email: str, phone: str
) -> str:
    for attempt in range(3):
        try:
            return _reserve_seats_once(
                concert_id, concert_seat_ids, name, email, phone
            )
        except MySQLError as error:
            if error.errno != 1213 or attempt == 2:
                raise
            time.sleep(0.05 * (attempt + 1))
    raise RuntimeError("Reservation retry loop ended unexpectedly.")


def _reserve_seats_once(
    concert_id: int, concert_seat_ids: list[int], name: str, email: str, phone: str
) -> str:
    selected = sorted(set(concert_seat_ids))
    if not selected or len(selected) != len(concert_seat_ids):
        raise ValueError("Choose one or more distinct seats.")
    with connection_scope() as connection:
        with transaction(connection):
            cursor = connection.cursor(dictionary=True)
            try:
                cursor.execute(
                    "UPDATE Orders o JOIN Concerts c ON c.concert_id = o.concert_id "
                    "SET o.status = 'EXPIRED' "
                    "WHERE o.concert_id = %s AND o.status = 'PENDING' "
                    "AND o.created_at + INTERVAL c.hold_duration_minutes MINUTE <= NOW()",
                    (concert_id,),
                )
                cursor.execute(
                    "SELECT concert_id, status, sales_start, sales_end, "
                    "max_seats_per_order FROM Concerts WHERE concert_id = %s FOR UPDATE",
                    (concert_id,),
                )
                concert = cursor.fetchone()
                if not concert:
                    raise ValueError("This concert is no longer available.")
                if concert["status"] != "ON_SALE":
                    raise ValueError("This concert is not currently on sale.")
                cursor.execute("SELECT NOW() AS server_now")
                now = cursor.fetchone()["server_now"]
                if not (concert["sales_start"] <= now < concert["sales_end"]):
                    raise ValueError("Ticket sales are outside the sales window.")
                if len(selected) > concert["max_seats_per_order"]:
                    raise ValueError(
                        f"You can reserve at most {concert['max_seats_per_order']} seats."
                    )

                placeholders = ", ".join(["%s"] * len(selected))
                cursor.execute(
                    "SELECT cs.concert_seat_id, cs.hold_order_id, s.is_active, "
                    "EXISTS (SELECT 1 FROM Tickets t "
                    "WHERE t.concert_seat_id = cs.concert_seat_id "
                    "AND t.voided_at IS NULL) AS has_ticket "
                    "FROM ConcertSeats cs JOIN Seats s ON s.seat_id = cs.seat_id "
                    f"WHERE cs.concert_id = %s AND cs.concert_seat_id IN ({placeholders}) "
                    "ORDER BY cs.concert_seat_id FOR UPDATE",
                    (concert_id, *selected),
                )
                rows = cursor.fetchall()
                if len(rows) != len(selected):
                    raise ValueError("One or more selected seats do not belong to this concert.")
                if any(row["hold_order_id"] is not None or row["has_ticket"] for row in rows):
                    raise ValueError("A selected seat is already held or sold. Choose another seat.")
                if any(not row["is_active"] for row in rows):
                    raise ValueError("A selected seat is out of service.")

                order_id = str(uuid.uuid4())
                cursor.execute(
                    "INSERT INTO Orders "
                    "(order_id, concert_id, customer_name, customer_email, customer_phone) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (order_id, concert_id, name.strip(), email.strip(), phone.strip()),
                )
                cursor.execute(
                    f"UPDATE ConcertSeats SET hold_order_id = %s "
                    f"WHERE concert_id = %s AND concert_seat_id IN ({placeholders})",
                    (order_id, concert_id, *selected),
                )
                if cursor.rowcount != len(selected):
                    raise RuntimeError("Not all selected seats were held.")
                return order_id
            finally:
                cursor.close()


def _new_ticket_values(event_year: int) -> tuple[str, str, str]:
    ticket_id = str(uuid.uuid4())
    suffix = "".join(secrets.choice(SERIAL_ALPHABET) for _ in range(5))
    serial = f"CH-{event_year:04d}-{suffix}"
    qr_token = hashlib.sha256(secrets.token_bytes(32)).hexdigest()
    return ticket_id, serial, qr_token


def prepare_mock_payment(order_id: str) -> str:
    """Create one INITIATED Mock Payment record for a held order."""
    with connection_scope() as connection:
        with transaction(connection):
            cursor = connection.cursor(dictionary=True)
            try:
                cursor.execute(
                    "SELECT o.order_id, o.status, o.created_at, "
                    "c.hold_duration_minutes FROM Orders o "
                    "JOIN Concerts c ON c.concert_id=o.concert_id "
                    "WHERE o.order_id=%s FOR UPDATE",
                    (order_id,),
                )
                order = cursor.fetchone()
                if not order:
                    raise ValueError("Order not found.")
                if order["status"] != "PENDING":
                    raise ValueError(f"This order is {order['status']} and cannot start payment.")
                cursor.execute("SELECT NOW() AS server_now")
                now = cursor.fetchone()["server_now"]
                if now >= order["created_at"] + timedelta(
                    minutes=order["hold_duration_minutes"]
                ):
                    cursor.execute(
                        "UPDATE Orders SET status='EXPIRED' WHERE order_id=%s",
                        (order_id,),
                    )
                    return "EXPIRED"
                cursor.execute(
                    "SELECT status FROM Payments WHERE order_id=%s FOR UPDATE",
                    (order_id,),
                )
                existing = cursor.fetchone()
                if existing:
                    if existing["status"] == "INITIATED":
                        return "INITIATED"
                    raise ValueError("This order already has a completed payment attempt.")
                cursor.execute(
                    "SELECT price FROM ConcertSeats WHERE hold_order_id=%s "
                    "ORDER BY concert_seat_id FOR UPDATE",
                    (order_id,),
                )
                total = sum((row["price"] for row in cursor.fetchall()), start=0)
                if total <= 0:
                    raise ValueError("This order has no payable held seats.")
                conversation_id = f"MOCK-CONV-{uuid.uuid4().hex.upper()}"
                cursor.execute(
                    "INSERT INTO Payments (order_id, conversation_id, amount, currency) "
                    "VALUES (%s, %s, %s, 'TRY')",
                    (order_id, conversation_id, total),
                )
                return "INITIATED"
            finally:
                cursor.close()


def process_mock_payment(order_id: str, outcome: str = "SUCCESS") -> str:
    """Process a mock payment and follow the mandatory SUCCESS/PAID/Tickets order."""
    if outcome not in ("SUCCESS", "FAILURE"):
        raise ValueError("Choose SUCCESS or FAILURE.")
    with connection_scope() as connection:
        with transaction(connection):
            cursor = connection.cursor(dictionary=True)
            try:
                cursor.execute(
                    "SELECT o.order_id, o.status, o.concert_id, o.created_at, "
                    "o.customer_email, o.customer_phone, "
                    "c.hold_duration_minutes, c.event_datetime "
                    "FROM Orders o JOIN Concerts c ON c.concert_id = o.concert_id "
                    "WHERE o.order_id = %s FOR UPDATE",
                    (order_id,),
                )
                order = cursor.fetchone()
                if not order:
                    raise ValueError("Order not found.")
                cursor.execute(
                    "SELECT payment_id, amount, status FROM Payments "
                    "WHERE order_id=%s FOR UPDATE",
                    (order_id,),
                )
                payment = cursor.fetchone()
                if order["status"] in ("EXPIRED", "FAILED"):
                    if not payment or payment["status"] != "INITIATED":
                        raise ValueError(
                            "A late payment can only complete an existing initiated payment."
                        )
                    if outcome == "SUCCESS":
                        cursor.execute(
                            "UPDATE Payments SET status='SUCCESS', "
                            "external_payment_id=%s, completed_at=NOW() "
                            "WHERE payment_id=%s",
                            (f"MOCK-PAY-{uuid.uuid4().hex.upper()}", payment["payment_id"]),
                        )
                        cursor.execute(
                            "INSERT INTO Refunds "
                            "(payment_id, external_refund_id, amount, reason, status, processed_by) "
                            "SELECT p.payment_id, %s, p.amount, 'LATE_PAYMENT', 'INITIATED', c.created_by "
                            "FROM Payments p "
                            "JOIN Orders o ON o.order_id=p.order_id "
                            "JOIN Concerts c ON c.concert_id=o.concert_id "
                            "WHERE p.payment_id=%s",
                            (f"MOCK-REF-{uuid.uuid4().hex.upper()}", payment["payment_id"]),
                        )
                        refund_id = cursor.lastrowid
                        cursor.execute(
                            "UPDATE Refunds SET status='SUCCESS', completed_at=NOW() "
                            "WHERE refund_id=%s",
                            (refund_id,),
                        )
                        return "LATE_REFUND"
                    cursor.execute(
                        "UPDATE Payments SET status='FAILURE', "
                        "error_code='MOCK_DECLINED', completed_at=NOW() "
                        "WHERE payment_id=%s",
                        (payment["payment_id"],),
                    )
                    return order["status"]
                if order["status"] != "PENDING":
                    raise ValueError(f"This order is {order['status']} and cannot be paid.")
                cursor.execute("SELECT NOW() AS server_now")
                now = cursor.fetchone()["server_now"]
                expires = order["created_at"] + timedelta(
                    minutes=order["hold_duration_minutes"]
                )
                if now >= expires:
                    cursor.execute(
                        "UPDATE Orders SET status = 'EXPIRED' WHERE order_id = %s",
                        (order_id,),
                    )
                    if not payment or payment["status"] != "INITIATED":
                        return "EXPIRED"
                    if outcome == "SUCCESS":
                        cursor.execute(
                            "UPDATE Payments SET status='SUCCESS', "
                            "external_payment_id=%s, completed_at=NOW() "
                            "WHERE payment_id=%s",
                            (f"MOCK-PAY-{uuid.uuid4().hex.upper()}", payment["payment_id"]),
                        )
                        cursor.execute(
                            "INSERT INTO Refunds "
                            "(payment_id, external_refund_id, amount, reason, status, processed_by) "
                            "SELECT p.payment_id, %s, p.amount, 'LATE_PAYMENT', 'INITIATED', c.created_by "
                            "FROM Payments p "
                            "JOIN Orders o ON o.order_id=p.order_id "
                            "JOIN Concerts c ON c.concert_id=o.concert_id "
                            "WHERE p.payment_id=%s",
                            (f"MOCK-REF-{uuid.uuid4().hex.upper()}", payment["payment_id"]),
                        )
                        refund_id = cursor.lastrowid
                        cursor.execute(
                            "UPDATE Refunds SET status='SUCCESS', completed_at=NOW() "
                            "WHERE refund_id=%s",
                            (refund_id,),
                        )
                        return "LATE_REFUND"
                    cursor.execute(
                        "UPDATE Payments SET status='FAILURE', "
                        "error_code='MOCK_DECLINED', completed_at=NOW() "
                        "WHERE payment_id=%s",
                        (payment["payment_id"],),
                    )
                    return "EXPIRED"

                cursor.execute(
                    "SELECT concert_seat_id, price FROM ConcertSeats "
                    "WHERE hold_order_id = %s ORDER BY concert_seat_id FOR UPDATE",
                    (order_id,),
                )
                held_seats = cursor.fetchall()
                if not held_seats:
                    raise ValueError("This order has no held seats.")
                total = sum((row["price"] for row in held_seats), start=0)
                if total <= 0:
                    raise ValueError("The schema does not permit a zero-value payment.")

                if payment:
                    if payment["status"] != "INITIATED" or payment["amount"] != total:
                        raise ValueError("The initiated payment does not match the held seats.")
                    payment_id = payment["payment_id"]
                else:
                    conversation_id = f"MOCK-CONV-{uuid.uuid4().hex.upper()}"
                    cursor.execute(
                        "INSERT INTO Payments (order_id, conversation_id, amount, currency) "
                        "VALUES (%s, %s, %s, 'TRY')",
                        (order_id, conversation_id, total),
                    )
                    payment_id = cursor.lastrowid
                if outcome == "FAILURE":
                    cursor.execute(
                        "UPDATE Payments SET status = 'FAILURE', error_code = %s, "
                        "completed_at = NOW() WHERE payment_id = %s",
                        ("MOCK_DECLINED", payment_id),
                    )
                    cursor.execute(
                        "UPDATE Orders SET status = 'FAILED' WHERE order_id = %s",
                        (order_id,),
                    )
                    return "FAILED"

                cursor.execute(
                    "UPDATE Payments SET status = 'SUCCESS', "
                    "external_payment_id = %s, completed_at = NOW() "
                    "WHERE payment_id = %s",
                    (f"MOCK-PAY-{uuid.uuid4().hex.upper()}", payment_id),
                )
                cursor.execute(
                    "UPDATE Orders SET status = 'PAID' WHERE order_id = %s",
                    (order_id,),
                )
                for seat in held_seats:
                    ticket_id, serial, qr_token = _new_ticket_values(
                        order["event_datetime"].year
                    )
                    cursor.execute(
                        "INSERT INTO Tickets "
                        "(ticket_id, order_id, concert_seat_id, serial_no, qr_token, price_paid) "
                        "VALUES (%s, %s, %s, %s, %s, %s)",
                        (ticket_id, order_id, seat["concert_seat_id"], serial,
                         qr_token, seat["price"]),
                    )
                cursor.execute(
                    "INSERT INTO TicketDeliveries "
                    "(order_id, channel, destination, status, sent_at, triggered_by) "
                    "VALUES (%s, 'EMAIL', %s, 'SENT', NOW(), NULL)",
                    (order_id, order["customer_email"]),
                )
                cursor.execute(
                    "INSERT INTO TicketDeliveries "
                    "(order_id, channel, destination, status, sent_at, triggered_by) "
                    "VALUES (%s, 'SMS', %s, 'SENT', NOW(), NULL)",
                    (order_id, order["customer_phone"]),
                )
                return "PAID"
            finally:
                cursor.close()


def guest_order(order_id: str, email: str) -> dict[str, Any] | None:
    with connection_scope() as connection:
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT summary.*, concert.event_datetime "
                "FROM v_order_summary AS summary "
                "JOIN Concerts AS concert "
                "ON concert.concert_id = summary.concert_id "
                "WHERE summary.order_id = %s AND summary.customer_email = %s",
                (order_id.strip(), email.strip()),
            )
            order = cursor.fetchone()
            if not order:
                return None
            order["tickets"] = []
            if (
                order["order_status"] == "PAID"
                and order["payment_status"] == "SUCCESS"
            ):
                cursor.execute(
                    "SELECT ticket.ticket_id, ticket.serial_no, ticket.qr_token, "
                    "ticket.price_paid, ticket.issued_at, seat.block, "
                    "seat.row_no, seat.seat_no "
                    "FROM Tickets AS ticket "
                    "JOIN ConcertSeats AS concert_seat "
                    "ON concert_seat.concert_seat_id = ticket.concert_seat_id "
                    "JOIN Seats AS seat ON seat.seat_id = concert_seat.seat_id "
                    "WHERE ticket.order_id = %s AND ticket.voided_at IS NULL "
                    "ORDER BY ticket.serial_no",
                    (order_id.strip(),),
                )
                order["tickets"] = cursor.fetchall()
            return order
        finally:
            cursor.close()


def guest_orders_by_phone(email: str, phone: str) -> list[str]:
    rows = fetch_all(
        "SELECT order_id FROM Orders "
        "WHERE customer_email = %s "
        "AND REPLACE(customer_phone, ' ', '') = %s "
        "ORDER BY created_at DESC",
        (email.strip(), phone.replace(" ", "")),
    )
    return [str(row["order_id"]) for row in rows]


def guest_order_by_ticket(email: str, serial_no: str) -> str | None:
    row = fetch_one(
        "SELECT orders.order_id FROM Tickets AS ticket "
        "JOIN Orders AS orders ON orders.order_id = ticket.order_id "
        "WHERE orders.customer_email = %s AND ticket.serial_no = %s "
        "LIMIT 1",
        (email.strip(), serial_no.strip()),
    )
    return str(row["order_id"]) if row else None


def delivery_channels(order_id: str) -> list[str]:
    rows = fetch_all(
        "SELECT DISTINCT channel FROM TicketDeliveries "
        "WHERE order_id = %s ORDER BY channel",
        (order_id,),
    )
    return [str(row["channel"]) for row in rows]


def mock_payment_details(order_id: str, email: str) -> dict[str, Any] | None:
    """Return customer, seat and payment details for the isolated mock payment page."""
    with connection_scope() as connection:
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT summary.order_id, summary.concert_title, summary.customer_name, "
                "summary.customer_email, summary.order_status, summary.order_total, "
                "summary.hold_expires_at, payment.conversation_id, payment.status "
                "AS payment_status "
                "FROM v_order_summary summary "
                "LEFT JOIN Payments payment ON payment.order_id=summary.order_id "
                "WHERE summary.order_id=%s AND summary.customer_email=%s",
                (order_id.strip(), email.strip()),
            )
            details = cursor.fetchone()
            if not details:
                return None
            cursor.execute(
                "SELECT cs.concert_seat_id, s.block, s.row_no, s.seat_no, cs.price "
                "FROM ConcertSeats cs JOIN Seats s ON s.seat_id=cs.seat_id "
                "WHERE cs.hold_order_id=%s "
                "ORDER BY s.block, s.row_no, s.seat_no",
                (order_id.strip(),),
            )
            details["seats"] = cursor.fetchall()
            return details
        finally:
            cursor.close()


# Backwards-compatible names for existing tests and callers.
prepare_training_payment = prepare_mock_payment
process_training_payment = process_mock_payment
