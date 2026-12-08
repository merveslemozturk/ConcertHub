"""Gate validation with an audit row for accepted and rejected attempts."""

from typing import Any

from mysql.connector.errors import IntegrityError

from app.database import connection_scope, is_duplicate_key, transaction
from app.services.auth import Actor, require_role


def _record_scan(actor: Actor, concert_id: int, input_method: str,
                 submitted_value: str, result: str,
                 ticket_id: str | None) -> None:
    with connection_scope() as connection:
        with transaction(connection):
            cursor = connection.cursor()
            try:
                cursor.execute(
                    "INSERT INTO ScanLogs "
                    "(concert_id, ticket_id, scanned_by, input_method, "
                    "submitted_value, result) VALUES (%s, %s, %s, %s, %s, %s)",
                    (concert_id, ticket_id, actor.user_id, input_method,
                     submitted_value, result),
                )
            finally:
                cursor.close()


def validate_ticket(actor: Actor, concert_id: int, input_method: str,
                    submitted_value: str) -> dict[str, Any]:
    require_role(actor, "GATE_STAFF")
    if input_method not in ("QR", "SERIAL"):
        raise ValueError("Choose QR or serial-number validation.")
    value = submitted_value.strip()
    if not value or len(value) > 64:
        raise ValueError("Enter a QR token or ticket serial of at most 64 characters.")

    lookup = (
        "SELECT t.ticket_id, t.serial_no, t.voided_at, cs.concert_id AS ticket_concert_id, "
        "c.doors_open_time, NOW() AS server_now "
        "FROM Tickets t JOIN ConcertSeats cs ON cs.concert_seat_id=t.concert_seat_id "
        "JOIN Concerts c ON c.concert_id=cs.concert_id "
        "WHERE t.qr_token=%s" if input_method == "QR" else
        "SELECT t.ticket_id, t.serial_no, t.voided_at, cs.concert_id AS ticket_concert_id, "
        "c.doors_open_time, NOW() AS server_now "
        "FROM Tickets t JOIN ConcertSeats cs ON cs.concert_seat_id=t.concert_seat_id "
        "JOIN Concerts c ON c.concert_id=cs.concert_id "
        "WHERE t.serial_no=%s"
    )
    with connection_scope() as connection:
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute(lookup, (value,))
            ticket = cursor.fetchone()
            if ticket:
                cursor.execute(
                    "SELECT 1 FROM ScanLogs WHERE valid_ticket_id=%s",
                    (ticket["ticket_id"],),
                )
                used = cursor.fetchone() is not None
            else:
                used = False
        finally:
            cursor.close()

    ticket_id = ticket["ticket_id"] if ticket else None
    if not ticket or ticket["voided_at"] is not None:
        result = "INVALID"
    elif ticket["ticket_concert_id"] != concert_id:
        result = "WRONG_CONCERT"
    elif used:
        result = "ALREADY_USED"
    elif ticket["server_now"] < ticket["doors_open_time"]:
        result = "TOO_EARLY"
    else:
        result = "VALID"

    try:
        _record_scan(actor, concert_id, input_method, value, result, ticket_id)
    except IntegrityError as error:
        if result != "VALID" or not is_duplicate_key(error):
            raise
        result = "ALREADY_USED"
        _record_scan(actor, concert_id, input_method, value, result, ticket_id)
    return {"result": result, "serial_no": ticket["serial_no"] if ticket else None}


def entry_history(actor: Actor, concert_id: int) -> list[dict[str, Any]]:
    require_role(actor, "GATE_STAFF")
    with connection_scope() as connection:
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT scan_id, input_method, "
                "CASE WHEN input_method='QR' "
                "THEN CONCAT(LEFT(submitted_value, 8), '...') "
                "ELSE submitted_value END AS submitted_value, scanned_at, result, "
                "ticket_id FROM ScanLogs WHERE concert_id=%s "
                "ORDER BY scanned_at DESC LIMIT 200",
                (concert_id,),
            )
            return cursor.fetchall()
        finally:
            cursor.close()
