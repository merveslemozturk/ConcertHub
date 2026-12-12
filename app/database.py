"""MySQL connection and transaction helpers for the existing ConcertHub schema."""

from contextlib import contextmanager
import os
from typing import Any, Iterator

from dotenv import load_dotenv

load_dotenv()


class DatabaseConfigurationError(RuntimeError):
    """Raised when required connection settings are missing."""


def get_connection():
    """Open a fresh connection using credentials from the local .env file."""
    required = ("MYSQL_HOST", "MYSQL_USER", "MYSQL_PASSWORD", "MYSQL_DATABASE")
    missing = [key for key in required if not os.getenv(key)]
    if missing:
        raise DatabaseConfigurationError(
            "Missing MySQL settings in .env: " + ", ".join(missing)
        )

    import mysql.connector

    return mysql.connector.connect(
        host=os.environ["MYSQL_HOST"],
        port=int(os.getenv("MYSQL_PORT", "3306")),
        user=os.environ["MYSQL_USER"],
        password=os.environ["MYSQL_PASSWORD"],
        database=os.environ["MYSQL_DATABASE"],
        autocommit=False,
        connection_timeout=5,
    )


@contextmanager
def connection_scope() -> Iterator[Any]:
    connection = get_connection()
    try:
        yield connection
    finally:
        connection.close()


@contextmanager
def transaction(connection: Any) -> Iterator[Any]:
    """Commit a successful unit of work and roll back every failed one."""
    try:
        yield connection
        connection.commit()
    except BaseException:
        connection.rollback()
        raise


def fetch_all(sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    with connection_scope() as connection:
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute(sql, params)
            return cursor.fetchall()
        finally:
            cursor.close()


def fetch_one(sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
    with connection_scope() as connection:
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute(sql, params)
            return cursor.fetchone()
        finally:
            cursor.close()


def schema_status() -> dict[str, Any]:
    """Inspect, but never create or modify, required tables and views."""
    tables = ("Users", "Concerts", "Seats", "Orders", "ConcertSeats",
              "Payments", "Refunds", "Tickets", "TicketDeliveries", "ScanLogs",
              "DocumentSequences")
    views = ("v_concert_seat_status", "v_order_summary",
             "v_refund_eligibility", "v_concert_sales_summary",
             "v_orders_masked", "v_ticket_deliveries_masked")
    with connection_scope() as connection:
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT TABLE_NAME, TABLE_TYPE FROM information_schema.TABLES "
                "WHERE TABLE_SCHEMA = DATABASE()"
            )
            found = {row["TABLE_NAME"]: row["TABLE_TYPE"] for row in cursor.fetchall()}
            cursor.execute("SHOW GRANTS")
            grants = "\n".join(str(next(iter(row.values()))) for row in cursor.fetchall())
            can_inspect_events = "EVENT" in grants.upper() or "ALL PRIVILEGES" in grants.upper()
            has_expiry_event = None
            if can_inspect_events:
                cursor.execute(
                    "SELECT EVENT_NAME FROM information_schema.EVENTS "
                    "WHERE EVENT_SCHEMA=DATABASE() AND EVENT_NAME='ev_expire_stale_orders'"
                )
                has_expiry_event = cursor.fetchone() is not None
            cursor.execute("SELECT @@event_scheduler AS event_scheduler")
            event_scheduler = cursor.fetchone()["event_scheduler"]
            return {
                "tables": {name: name in found and found[name] == "BASE TABLE" for name in tables},
                "views": {name: name in found and found[name] == "VIEW" for name in views},
                "masked_views": sorted(
                    name for name, kind in found.items()
                    if kind == "VIEW" and "mask" in name.lower()
                ),
                "gapless_document_tables": all(
                        name in found for name in ("DocumentSequences",)
                ),
                "expiry_event": has_expiry_event,
                "event_scheduler": event_scheduler,
            }
        finally:
            cursor.close()


def friendly_database_error(error: Exception) -> str:
    code = getattr(error, "errno", None)
    message = str(getattr(error, "msg", error))
    if code == 1062:
        return "This record already exists. Check the concert, seat, ticket, or reference number."
    if code in (1217, 1451):
        return "This item is still referenced by other records and cannot be deleted."
    if code in (1216, 1452):
        return "A referenced record does not exist. Refresh the form and select a valid item."
    if code == 3819:
        return "The values do not meet a database validation rule. Review the required fields and formats."
    if code == 1644:
        if message.startswith("BR-"):
            rule = message.split(":", 1)[0]
            return f"Business rule {rule} rejected this action: {message.partition(':')[2].strip()}"
        return "A ConcertHub business rule rejected this action."
    if code == 1146:
        return "A required ConcertHub table or view is missing. Ask the Database Designer to verify the schema."
    if code in (1045, 2003, 2005):
        return "Unable to connect to MySQL. Check the local .env settings and server availability."
    return "The database operation failed. No changes were saved."


def is_duplicate_key(error: Exception) -> bool:
    return getattr(error, "errno", None) == 1062
