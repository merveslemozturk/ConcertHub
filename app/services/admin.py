"""Administrative concert, inventory, order, and delivery operations."""

from typing import Any

from app.database import connection_scope, fetch_all, transaction
from app.services.auth import Actor, require_role


MAX_VENUE_CAPACITY = 500
REFUND_POLICY = (
    "Refund eligibility follows BR-08: 100% at 168+ hours, "
    "50% at 48-167 hours, and 0% within 48 hours."
)


def _lock_concert_and_get_seat_count(cursor: Any, concert_id: int) -> int:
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
    return int(cursor.fetchone()[0])


def _lock_concert_and_check_capacity(cursor: Any, concert_id: int) -> None:
    if _lock_concert_and_get_seat_count(cursor, concert_id) >= MAX_VENUE_CAPACITY:
        raise ValueError("A concert venue cannot have more than 500 seats.")


def create_concert(actor: Actor, values: dict[str, Any]) -> int:
    require_role(actor, "ADMIN")
    if values["status"] not in ("DRAFT", "ON_SALE", "CLOSED"):
        raise ValueError("Create concerts as DRAFT, ON_SALE, or CLOSED; use the cancellation action later.")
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
                        REFUND_POLICY, values["status"], actor.user_id,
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
                        "Use the cancellation action to expire pending orders."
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
                        REFUND_POLICY, values["status"], concert_id,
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
                _lock_concert_and_check_capacity(cursor, concert_id)
                cursor.execute(
                    "INSERT INTO ConcertSeats (concert_id, seat_id, price) "
                    "VALUES (%s, %s, %s)",
                    (concert_id, seat_id, price),
                )
            finally:
                cursor.close()


def assign_existing_seat_to_concert(
    actor: Actor,
    concert_id: int,
    seat_id: int,
    price: float,
) -> int:
    """Assign an existing active physical seat and price in one transaction."""
    require_role(actor, "ADMIN")
    with connection_scope() as connection:
        with transaction(connection):
            cursor = connection.cursor()
            try:
                _lock_concert_and_check_capacity(cursor, concert_id)
                cursor.execute(
                    "SELECT is_active FROM Seats WHERE seat_id=%s FOR UPDATE",
                    (seat_id,),
                )
                seat = cursor.fetchone()
                if seat is None:
                    raise ValueError("Seat not found.")
                if not seat[0]:
                    raise ValueError("An inactive seat cannot be assigned to a concert.")
                cursor.execute(
                    "INSERT INTO ConcertSeats (concert_id, seat_id, price) "
                    "VALUES (%s, %s, %s)",
                    (concert_id, seat_id, price),
                )
                return int(cursor.lastrowid)
            finally:
                cursor.close()


def create_and_assign_seat(
    actor: Actor,
    concert_id: int,
    block: str,
    row_no: int,
    seat_no: int,
    pos_x: int,
    pos_y: int,
    price: float,
) -> int:
    """Create a physical seat and assign its concert price atomically."""
    require_role(actor, "ADMIN")
    with connection_scope() as connection:
        with transaction(connection):
            cursor = connection.cursor()
            try:
                _lock_concert_and_check_capacity(cursor, concert_id)
                cursor.execute(
                    "INSERT INTO Seats (block, row_no, seat_no, pos_x, pos_y) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (block.strip(), row_no, seat_no, pos_x, pos_y),
                )
                seat_id = cursor.lastrowid
                cursor.execute(
                    "INSERT INTO ConcertSeats (concert_id, seat_id, price) "
                    "VALUES (%s, %s, %s)",
                    (concert_id, seat_id, price),
                )
                return int(cursor.lastrowid)
            finally:
                cursor.close()


def apply_arena_seat_price(
    actor: Actor,
    concert_id: int,
    operations: list[dict[str, Any]],
    price: float,
) -> None:
    """Apply one price to selected seats and add new positions atomically."""
    require_role(actor, "ADMIN")
    if not operations:
        raise ValueError("Select at least one seat in the arena.")
    if len(operations) > MAX_VENUE_CAPACITY:
        raise ValueError("A concert venue cannot have more than 500 seats.")

    allowed_kinds = {"REPRICE", "ASSIGN", "CREATE"}
    operation_keys = []
    for operation in operations:
        kind = operation.get("kind")
        if kind not in allowed_kinds:
            raise ValueError("The selected arena action is invalid.")
        if kind == "REPRICE":
            operation_keys.append((kind, operation.get("concert_seat_id")))
        elif kind == "ASSIGN":
            operation_keys.append((kind, operation.get("seat_id")))
        else:
            operation_keys.append(
                (
                    kind,
                    operation.get("block"),
                    operation.get("row_no"),
                    operation.get("seat_no"),
                )
            )
    if len(operation_keys) != len(set(operation_keys)):
        raise ValueError("A seat was included more than once.")

    seats_to_add = sum(
        operation["kind"] in {"ASSIGN", "CREATE"}
        for operation in operations
    )
    with connection_scope() as connection:
        with transaction(connection):
            cursor = connection.cursor()
            try:
                configured_seats = _lock_concert_and_get_seat_count(
                    cursor, concert_id
                )
                if configured_seats + seats_to_add > MAX_VENUE_CAPACITY:
                    raise ValueError(
                        "A concert venue cannot have more than 500 seats."
                    )

                for operation in operations:
                    kind = operation["kind"]
                    if kind == "REPRICE":
                        concert_seat_id = int(operation["concert_seat_id"])
                        cursor.execute(
                            "SELECT concert_seat_id FROM ConcertSeats "
                            "WHERE concert_seat_id=%s AND concert_id=%s FOR UPDATE",
                            (concert_seat_id, concert_id),
                        )
                        if cursor.fetchone() is None:
                            raise ValueError(
                                "A selected seat does not belong to this concert."
                            )
                        cursor.execute(
                            "SELECT seat_status FROM v_concert_seat_status "
                            "WHERE concert_seat_id=%s",
                            (concert_seat_id,),
                        )
                        status = cursor.fetchone()
                        if status is None or status[0] != "AVAILABLE":
                            raise ValueError(
                                "Only available seats can be repriced."
                            )
                        cursor.execute(
                            "UPDATE ConcertSeats SET price=%s "
                            "WHERE concert_seat_id=%s",
                            (price, concert_seat_id),
                        )
                    elif kind == "ASSIGN":
                        seat_id = int(operation["seat_id"])
                        cursor.execute(
                            "SELECT is_active FROM Seats WHERE seat_id=%s FOR UPDATE",
                            (seat_id,),
                        )
                        seat = cursor.fetchone()
                        if seat is None:
                            raise ValueError("A selected physical seat was not found.")
                        if not seat[0]:
                            raise ValueError(
                                "An inactive seat cannot be assigned to a concert."
                            )
                        cursor.execute(
                            "INSERT INTO ConcertSeats (concert_id, seat_id, price) "
                            "VALUES (%s, %s, %s)",
                            (concert_id, seat_id, price),
                        )
                    else:
                        cursor.execute(
                            "INSERT INTO Seats "
                            "(block, row_no, seat_no, pos_x, pos_y) "
                            "VALUES (%s, %s, %s, %s, %s)",
                            (
                                str(operation["block"]).strip(),
                                int(operation["row_no"]),
                                int(operation["seat_no"]),
                                int(operation["pos_x"]),
                                int(operation["pos_y"]),
                            ),
                        )
                        cursor.execute(
                            "INSERT INTO ConcertSeats (concert_id, seat_id, price) "
                            "VALUES (%s, %s, %s)",
                            (concert_id, cursor.lastrowid, price),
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


def cancel_concert(actor: Actor, concert_id: int) -> None:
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
                    "UPDATE Concerts SET status='CANCELLED' WHERE concert_id=%s",
                    (concert_id,),
                )
                cursor.execute(
                    "UPDATE Orders SET status='EXPIRED' "
                    "WHERE concert_id=%s AND status='PENDING'",
                    (concert_id,),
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


def list_arena_inventory(actor: Actor, concert_id: int) -> list[dict[str, Any]]:
    """Return physical seats and their assignment/status for one concert."""
    require_role(actor, "ADMIN")
    return fetch_all(
        "SELECT s.seat_id, cs.concert_seat_id, s.block, s.row_no, s.seat_no, "
        "s.pos_x, s.pos_y, cs.price, s.is_active, "
        "COALESCE(v.seat_status, IF(s.is_active, 'UNASSIGNED', 'BLOCKED')) "
        "AS seat_status, v.hold_expires_at "
        "FROM Seats s "
        "LEFT JOIN ConcertSeats cs "
        "ON cs.seat_id=s.seat_id AND cs.concert_id=%s "
        "LEFT JOIN v_concert_seat_status v "
        "ON v.concert_seat_id=cs.concert_seat_id "
        "ORDER BY s.block, s.row_no, s.seat_no",
        (concert_id,),
    )


def list_orders(actor: Actor) -> list[dict[str, Any]]:
    require_role(actor, "ADMIN")
    return fetch_all(
        "SELECT order_id, concert_id, concert_title, customer_name, customer_email, "
        "order_status, created_at, seat_count, order_total, payment_status, refunded_total "
        "FROM v_order_summary ORDER BY created_at DESC"
    )


def eligible_refunds(actor: Actor) -> list[dict[str, Any]]:
    require_role(actor, "ADMIN")
    return fetch_all(
        "SELECT r.order_id, r.payment_id, r.concert_id, r.concert_title, "
        "r.concert_status, r.event_datetime, r.paid_amount, r.hours_until_event, "
        "r.refund_percent, r.eligible_amount "
        "FROM v_refund_eligibility r "
        "WHERE r.refund_percent > 0 "
        "AND NOT EXISTS ("
        "  SELECT 1 FROM Refunds x "
        "  WHERE x.payment_id=r.payment_id "
        "  AND x.status IN ('INITIATED','SUCCESS')"
        ") "
        "ORDER BY r.event_datetime"
    )


def refund_history(actor: Actor) -> list[dict[str, Any]]:
    require_role(actor, "ADMIN")
    return fetch_all(
        "SELECT r.refund_id, r.refund_no, r.status, r.reason, r.amount, "
        "r.created_at, r.completed_at, p.order_id, o.status AS order_status "
        "FROM Refunds r "
        "JOIN Payments p ON p.payment_id=r.payment_id "
        "JOIN Orders o ON o.order_id=p.order_id "
        "ORDER BY r.created_at DESC"
    )


def initiate_refund(actor: Actor, order_id: str) -> int:
    require_role(actor, "ADMIN")
    with connection_scope() as connection:
        with transaction(connection):
            cursor = connection.cursor(dictionary=True)
            try:
                cursor.execute(
                    "SELECT r.payment_id, r.eligible_amount, r.concert_status "
                    "FROM v_refund_eligibility r WHERE r.order_id=%s",
                    (order_id,),
                )
                row = cursor.fetchone()
                if not row:
                    raise ValueError("This order is not eligible for a refund.")
                cursor.execute(
                    "INSERT INTO Refunds "
                    "(payment_id, amount, reason, status, processed_by) "
                    "VALUES (%s, %s, %s, 'INITIATED', %s)",
                    (
                        row["payment_id"],
                        row["eligible_amount"],
                        "CONCERT_CANCELLED" if row["concert_status"] == "CANCELLED"
                        else "CUSTOMER_REQUEST",
                        actor.user_id,
                    ),
                )
                return int(cursor.lastrowid)
            finally:
                cursor.close()


def complete_refund(actor: Actor, refund_id: int) -> str:
    require_role(actor, "ADMIN")
    with connection_scope() as connection:
        with transaction(connection):
            cursor = connection.cursor(dictionary=True)
            try:
                cursor.execute(
                    "SELECT refund_id, status, refund_no FROM Refunds "
                    "WHERE refund_id=%s FOR UPDATE",
                    (refund_id,),
                )
                row = cursor.fetchone()
                if not row:
                    raise ValueError("Refund not found.")
                if row["status"] != "INITIATED":
                    raise ValueError("Only an INITIATED refund can be completed.")
                cursor.execute(
                    "UPDATE Refunds SET status='SUCCESS', completed_at=NOW() "
                    "WHERE refund_id=%s",
                    (refund_id,),
                )
                cursor.execute(
                    "SELECT refund_no FROM Refunds WHERE refund_id=%s",
                    (refund_id,),
                )
                return str(cursor.fetchone()["refund_no"])
            finally:
                cursor.close()


def delivery_history(actor: Actor) -> list[dict[str, Any]]:
    require_role(actor, "ADMIN")
    return fetch_all(
        "SELECT d.delivery_id, d.order_id, d.channel, d.destination, d.status, "
        "d.error_message, d.triggered_by, d.created_at, d.sent_at "
        "FROM TicketDeliveries d ORDER BY d.created_at DESC"
    )


def resend_tickets(actor: Actor, order_id: str, channels: tuple[str, ...]) -> int:
    require_role(actor, "ADMIN")
    if not channels:
        raise ValueError("Select at least one delivery channel.")
    with connection_scope() as connection:
        with transaction(connection):
            cursor = connection.cursor(dictionary=True)
            try:
                cursor.execute(
                    "SELECT order_id, status, customer_email, customer_phone "
                    "FROM Orders WHERE order_id=%s FOR UPDATE",
                    (order_id,),
                )
                order = cursor.fetchone()
                if not order:
                    raise ValueError("Order not found.")
                if order["status"] != "PAID":
                    raise ValueError("Tickets can only be resent for a PAID order.")
                created = 0
                for channel in channels:
                    if channel not in ("EMAIL", "SMS"):
                        raise ValueError("Delivery channel is invalid.")
                    destination = (
                        order["customer_email"] if channel == "EMAIL"
                        else order["customer_phone"]
                    )
                    cursor.execute(
                        "INSERT INTO TicketDeliveries "
                        "(order_id, channel, destination, status, sent_at, triggered_by) "
                        "VALUES (%s, %s, %s, 'SENT', NOW(), %s)",
                        (order_id, channel, destination, actor.user_id),
                    )
                    created += 1
                return created
            finally:
                cursor.close()
