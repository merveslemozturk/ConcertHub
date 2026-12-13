"""Live analytics sourced only from the supplied MySQL views."""

from app.database import fetch_all
from app.services.auth import Actor, require_role


def dashboard_data(actor: Actor) -> list[dict]:
    require_role(actor, "ADMIN", "FINANCE")
    return fetch_all(
        "SELECT concert_id, title, status, event_datetime, total_seats, sold_seats, "
        "held_seats, available_seats, gross_revenue, refunded_amount, net_revenue, "
        "checked_in_count FROM v_concert_sales_summary ORDER BY event_datetime"
    )


def order_report(actor: Actor) -> list[dict]:
    require_role(actor, "ADMIN")
    return fetch_all(
        "SELECT order_id, concert_id, concert_title, customer_name, customer_email, "
        "order_status, created_at, hold_expires_at, seat_count, order_total, "
        "payment_id, payment_status, refunded_total "
        "FROM v_order_summary ORDER BY created_at DESC"
    )


def refund_report(actor: Actor) -> list[dict]:
    require_role(actor, "ADMIN", "FINANCE")
    return fetch_all(
        "SELECT order_id, payment_id, concert_id, concert_title, concert_status, "
        "event_datetime, paid_amount, hours_until_event, refund_percent, eligible_amount "
        "FROM v_refund_eligibility ORDER BY event_datetime"
    )


def masked_orders(actor: Actor, limit: int = 200) -> list[dict]:
    require_role(actor, "FINANCE", "ADMIN")
    return fetch_all(
        "SELECT order_id, concert_id, customer_name_masked, customer_email_masked, "
        "customer_phone_masked, status, created_at "
        "FROM v_orders_masked ORDER BY created_at DESC LIMIT %s",
        (limit,),
    )


def masked_deliveries(actor: Actor, limit: int = 200) -> list[dict]:
    require_role(actor, "FINANCE", "ADMIN")
    return fetch_all(
        "SELECT delivery_id, order_id, channel, destination_masked, status, "
        "error_message, triggered_by, created_at, sent_at "
        "FROM v_ticket_deliveries_masked ORDER BY created_at DESC LIMIT %s",
        (limit,),
    )
