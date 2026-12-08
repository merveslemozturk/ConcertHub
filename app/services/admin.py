"""Administrative concert, inventory, order, refund, and delivery operations."""

from typing import Any

from app.database import connection_scope, fetch_all, transaction
from app.services.auth import Actor, require_role


def create_concert(actor: Actor, values: dict[str, Any]) -> int:
    require_role(actor, "ADMIN")
    if values["status"] not in ("DRAFT", "ON_SALE", "CLOSED"):
        raise ValueError("Create concerts as DRAFT, ON_SALE, or CLOSED; use the cancellation workflow later.")
    with connection_scope() as connection:
        with transaction(connection):
            cursor = connection.cursor()
            try:
                cursor.execute(
                    "INSERT INTO Concerts "
                    "(title, description, event_datetime, doors_open_time, sales_start, "
                    "sales_end, max_seats_per_order, hold_duration_minutes, "
                    "refund_policy_text, status, created_by) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    (
                        values["title"], values["description"], values["event_datetime"],
                        values["doors_open_time"], values["sales_start"], values["sales_end"],
                        values["max_seats_per_order"], values["hold_duration_minutes"],
                        values["refund_policy_text"], values["status"], actor.user_id,
                    ),
                )
                return int(cursor.lastrowid)
            finally:
                cursor.close()


def update_concert(actor: Actor, concert_id: int, values: dict[str, Any]) -> None:
    require_role(actor, "ADMIN")
    with connection_scope() as connection:
        with transaction(connection):
            cursor = connection.cursor()
            try:
                cursor.execute(
                    "SELECT status FROM Concerts WHERE concert_id=%s FOR UPDATE",
                    (concert_id,),
                )
                current = cursor.fetchone()
                if current is None:
                    raise ValueError("Concert not found.")
                if values["status"] == "CANCELLED" and current[0] != "CANCELLED":
                    raise ValueError(
                        "Use the cancellation workflow so pending orders and refunds are handled."
                    )
                cursor.execute(
                    "UPDATE Concerts SET title=%s, description=%s, event_datetime=%s, "
                    "doors_open_time=%s, sales_start=%s, sales_end=%s, "
                    "max_seats_per_order=%s, hold_duration_minutes=%s, "
                    "refund_policy_text=%s, status=%s WHERE concert_id=%s",
                    (
                        values["title"], values["description"], values["event_datetime"],
                        values["doors_open_time"], values["sales_start"], values["sales_end"],
                        values["max_seats_per_order"], values["hold_duration_minutes"],
                        values["refund_policy_text"], values["status"], concert_id,
                    ),
                )
            finally:
                cursor.close()


def create_seat(actor: Actor, block: str, row_no: int, seat_no: int,
                pos_x: int, pos_y: int) -> int:
    require_role(actor, "ADMIN")
    with connection_scope() as connection:
        with transaction(connection):
            cursor = connection.cursor()
            try:
                cursor.execute(
                    "INSERT INTO Seats (block, row_no, seat_no, pos_x, pos_y) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (block.strip(), row_no, seat_no, pos_x, pos_y),
                )
                return int(cursor.lastrowid)
            finally:
                cursor.close()


def add_seat_to_concert(actor: Actor, concert_id: int, seat_id: int, price: float) -> None:
    require_role(actor, "ADMIN")
    with connection_scope() as connection:
        with transaction(connection):
            cursor = connection.cursor()
            try:
                cursor.execute(
                    "SELECT concert_id FROM Concerts WHERE concert_id=%s FOR UPDATE",
                    (concert_id,),
                )
                if cursor.fetchone() is None:
                    raise ValueError("Concert not found.")
                cursor.execute(
                    "SELECT COUNT(*) FROM ConcertSeats WHERE concert_id=%s",
                    (concert_id,),
                )
                count = cursor.fetchone()[0]
                if count >= 500:
                    raise ValueError("A concert venue cannot have more than 500 seats.")
                cursor.execute(
                    "INSERT INTO ConcertSeats (concert_id, seat_id, price) "
                    "VALUES (%s, %s, %s)",
                    (concert_id, seat_id, price),
                )
            finally:
                cursor.close()


def set_seat_price(actor: Actor, concert_seat_id: int, price: float) -> None:
    require_role(actor, "ADMIN")
    with connection_scope() as connection:
        with transaction(connection):
            cursor = connection.cursor()
            try:
                cursor.execute(
                    "SELECT concert_seat_id FROM ConcertSeats "
                    "WHERE concert_seat_id=%s FOR UPDATE",
                    (concert_seat_id,),
                )
                if cursor.fetchone() is None:
                    raise ValueError("Concert seat not found.")
                cursor.execute(
                    "SELECT seat_status FROM v_concert_seat_status "
                    "WHERE concert_seat_id=%s",
                    (concert_seat_id,),
                )
                status = cursor.fetchone()
                if status[0] != "AVAILABLE":
                    raise ValueError("Only available seats can be repriced.")
                cursor.execute(
                    "UPDATE ConcertSeats SET price=%s WHERE concert_seat_id=%s",
                    (price, concert_seat_id),
                )
            finally:
                cursor.close()


def set_seat_active(actor: Actor, concert_seat_id: int, active: bool) -> None:
    require_role(actor, "ADMIN")
    with connection_scope() as connection:
        with transaction(connection):
            cursor = connection.cursor()
            try:
                cursor.execute(
                    "SELECT seat_id FROM ConcertSeats "
                    "WHERE concert_seat_id=%s FOR UPDATE",
                    (concert_seat_id,),
                )
                seat_row = cursor.fetchone()
                if seat_row is None:
                    raise ValueError("Concert seat not found.")
                cursor.execute(
                    "SELECT seat_status FROM v_concert_seat_status "
                    "WHERE concert_seat_id=%s",
                    (concert_seat_id,),
                )
                status = cursor.fetchone()[0]
                if status not in ("AVAILABLE", "BLOCKED"):
                    raise ValueError("Only unsold, unheld seats can be activated or archived.")
                cursor.execute(
                    "UPDATE Seats SET is_active=%s WHERE seat_id=%s",
                    (active, seat_row[0]),
                )
            finally:
                cursor.close()


def delete_concert(actor: Actor, concert_id: int) -> None:
    require_role(actor, "ADMIN")
    with connection_scope() as connection:
        with transaction(connection):
            cursor = connection.cursor()
            try:
                cursor.execute(
                    "SELECT COUNT(*) FROM Tickets t JOIN ConcertSeats cs "
                    "ON cs.concert_seat_id=t.concert_seat_id "
                    "WHERE cs.concert_id=%s",
                    (concert_id,),
                )
                if cursor.fetchone()[0]:
                    raise ValueError("A concert with issued tickets cannot be deleted; cancel it instead.")
                cursor.execute("DELETE FROM ConcertSeats WHERE concert_id=%s", (concert_id,))
                cursor.execute("DELETE FROM Concerts WHERE concert_id=%s", (concert_id,))
                if cursor.rowcount != 1:
                    raise ValueError("Concert not found.")
            finally:
                cursor.close()


def cancel_concert_and_refund(actor: Actor, concert_id: int) -> None:
    require_role(actor, "ADMIN")
    with connection_scope() as connection:
        with transaction(connection):
            cursor = connection.cursor(dictionary=True)
            try:
                cursor.execute(
                    "SELECT status FROM Concerts WHERE concert_id=%s FOR UPDATE",
                    (concert_id,),
                )
                if cursor.fetchone() is None:
                    raise ValueError("Concert not found.")
                cursor.execute(
                    "SELECT COUNT(*) FROM Orders o "
                    "JOIN Payments p ON p.order_id=o.order_id AND p.status='SUCCESS' "
                    "LEFT JOIN (SELECT payment_id, SUM(amount) AS refunded_total "
                    "FROM Refunds WHERE status='SUCCESS' GROUP BY payment_id) r "
                    "ON r.payment_id=p.payment_id "
                    "WHERE o.concert_id=%s AND o.status='REFUNDED' "
                    "AND COALESCE(r.refunded_total, 0) < p.amount",
                    (concert_id,),
                )
                if cursor.fetchone()[0]:
                    raise ValueError(
                        "A paid order has a prior partial refund. The current schema "
                        "allows only one successful refund per payment; coordinate a "
                        "remainder-refund design with the Database Designer before cancellation."
                    )
                cursor.execute(
                    "UPDATE Concerts SET status='CANCELLED' WHERE concert_id=%s",
                    (concert_id,),
                )
                cursor.execute(
                    "UPDATE Orders SET status='EXPIRED' "
                    "WHERE concert_id=%s AND status='PENDING'",
                    (concert_id,),
                )
                cursor.execute(
                    "SELECT o.order_id, p.payment_id, p.amount "
                    "FROM Orders o JOIN Payments p ON p.order_id=o.order_id "
                    "WHERE o.concert_id=%s AND o.status='PAID' AND p.status='SUCCESS' "
                    "FOR UPDATE",
                    (concert_id,),
                )
                paid_orders = cursor.fetchall()
                for row in paid_orders:
                    cursor.execute(
                        "INSERT INTO Refunds "
                        "(payment_id, amount, reason, processed_by) "
                        "VALUES (%s, %s, 'CONCERT_CANCELLED', %s)",
                        (row["payment_id"], row["amount"], actor.user_id),
                    )
                    refund_id = cursor.lastrowid
                    cursor.execute(
                        "UPDATE Refunds SET status='SUCCESS', "
                        "external_refund_id=%s, completed_at=NOW() WHERE refund_id=%s",
                        (f"TRAINING-REFUND-{refund_id}", refund_id),
                    )
            finally:
                cursor.close()


def create_training_delivery(actor: Actor, order_id: str, channel: str,
                             destination: str) -> None:
    require_role(actor, "ADMIN")
    with connection_scope() as connection:
        with transaction(connection):
            cursor = connection.cursor()
            try:
                cursor.execute(
                    "INSERT INTO TicketDeliveries "
                    "(order_id, channel, destination, status, triggered_by) "
                    "VALUES (%s, %s, %s, 'PENDING', %s)",
                    (order_id, channel, destination.strip(), actor.user_id),
                )
            finally:
                cursor.close()


def list_concert_seats(actor: Actor, concert_id: int) -> list[dict[str, Any]]:
    require_role(actor, "ADMIN")
    return fetch_all(
        "SELECT concert_seat_id, block, row_no, seat_no, price, seat_status, "
        "hold_expires_at FROM v_concert_seat_status WHERE concert_id=%s "
        "ORDER BY block, row_no, seat_no",
        (concert_id,),
    )


def list_orders(actor: Actor) -> list[dict[str, Any]]:
    require_role(actor, "ADMIN")
    return fetch_all(
        "SELECT order_id, concert_id, concert_title, customer_name, customer_email, "
        "order_status, created_at, seat_count, order_total, payment_status, refunded_total "
        "FROM v_order_summary ORDER BY created_at DESC"
    )


def create_refund(actor: Actor, order_id: str, reason: str) -> None:
    require_role(actor, "ADMIN")
    with connection_scope() as connection:
        with transaction(connection):
            cursor = connection.cursor(dictionary=True)
            try:
                cursor.execute(
                    "SELECT o.order_id, o.status, o.concert_id, p.payment_id, p.amount, "
                    "c.status AS concert_status, c.event_datetime "
                    "FROM Orders o JOIN Payments p ON p.order_id=o.order_id "
                    "JOIN Concerts c ON c.concert_id=o.concert_id "
                    "WHERE o.order_id=%s AND p.status='SUCCESS' FOR UPDATE",
                    (order_id,),
                )
                row = cursor.fetchone()
                if not row:
                    raise ValueError("A successful payment for this order was not found.")
                if reason == "CONCERT_CANCELLED":
                    if row["concert_status"] != "CANCELLED":
                        raise ValueError("Cancel the concert before processing its cancellation refund.")
                    amount = row["amount"]
                elif reason == "LATE_PAYMENT":
                    if row["status"] not in ("EXPIRED", "FAILED"):
                        raise ValueError(
                            "A late-payment refund requires an EXPIRED or FAILED order."
                        )
                    amount = row["amount"]
                elif reason == "CUSTOMER_REQUEST":
                    if row["status"] != "PAID":
                        raise ValueError("Only PAID orders can receive a customer-request refund.")
                    cursor.execute(
                        "SELECT eligible_amount FROM v_refund_eligibility "
                        "WHERE order_id=%s",
                        (order_id,),
                    )
                    eligibility = cursor.fetchone()
                    amount = eligibility["eligible_amount"] if eligibility else 0
                    if amount <= 0:
                        raise ValueError("This order is not currently eligible for a refund.")
                else:
                    raise ValueError("Choose a supported refund reason.")
                cursor.execute(
                    "INSERT INTO Refunds (payment_id, amount, reason, processed_by) "
                    "VALUES (%s, %s, %s, %s)",
                    (row["payment_id"], amount, reason, actor.user_id),
                )
                refund_id = cursor.lastrowid
                cursor.execute(
                    "UPDATE Refunds SET status='SUCCESS', "
                    "external_refund_id=%s, completed_at=NOW() WHERE refund_id=%s",
                    (f"TRAINING-REFUND-{refund_id}", refund_id),
                )
            finally:
                cursor.close()


def list_deliveries(actor: Actor) -> list[dict[str, Any]]:
    require_role(actor, "ADMIN")
    return fetch_all(
        "SELECT delivery_id, order_id, channel, destination, status, "
        "error_message, created_at, sent_at FROM TicketDeliveries "
        "ORDER BY created_at DESC"
    )
