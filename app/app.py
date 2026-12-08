"""English-language Streamlit application for ConcertHub."""

import sys
from pathlib import Path
from datetime import datetime, timedelta
from typing import Any

PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import pandas as pd
import plotly.express as px
import streamlit as st

from app.database import (
    DatabaseConfigurationError,
    connection_scope,
    friendly_database_error,
    schema_status,
)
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
from app.services.tickets import decode_qr_image
from app.views.arena import render_arena_seat_picker
from app.views.tickets import render_ticket_cards

st.set_page_config(
    page_title="ConcertHub | Smart Ticketing",
    page_icon="🎵",
    layout="wide",
)

st.markdown(
    """
    <style>
    .stApp { background: #f5f6fb; color: #111827; }
    [data-testid="stSidebar"] { background: #111827; }
    [data-testid="stSidebar"] * { color: #f8fafc; }
    [data-testid="stSidebar"] input,
    [data-testid="stSidebar"] textarea {
        background: #ffffff !important;
        color: #111827 !important;
        border: 1px solid #64748b !important;
    }
    [data-testid="stSidebar"] input::placeholder,
    [data-testid="stSidebar"] textarea::placeholder { color: #475569 !important; }
    [data-testid="stSidebar"] input:focus,
    [data-testid="stSidebar"] textarea:focus {
        border-color: #fbbf24 !important;
        box-shadow: 0 0 0 2px #fbbf24 !important;
    }
    [data-testid="stSidebar"] [data-testid="stTextInput"] button {
        background: #ffffff !important;
        color: #1f2937 !important;
    }
    [data-testid="stSidebar"] [data-testid="stTextInput"] button svg {
        fill: #1f2937 !important;
    }
    [data-testid="stSidebar"] [data-testid="stWidgetLabel"] *,
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"] {
        color: #f8fafc !important;
    }
    [data-testid="stSidebar"] [data-testid="stForm"] button {
        background: #6d28d9 !important;
        border: 1px solid #c4b5fd !important;
        color: #ffffff !important;
    }
    [data-testid="stSidebar"] [data-testid="stForm"] button p {
        color: #ffffff !important;
    }
    [data-testid="stSidebar"] [data-testid="stForm"] button:hover {
        background: #5b21b6 !important;
    }
    .stApp button[kind="primary"] {
        background: #5b21b6 !important;
        border-color: #5b21b6 !important;
        color: #ffffff !important;
    }
    .stApp button[kind="primary"] p { color: #ffffff !important; }
    .stApp [data-testid="stWidgetLabel"] { color: #172554 !important; }
    .concert-card {
        background: white; border: 1px solid #e6e8f0; border-radius: 14px;
        padding: 1.1rem; margin-bottom: .7rem;
    }
    .brand { color: #5b36c7; font-weight: 800; letter-spacing: .03em; }
    </style>
    """,
    unsafe_allow_html=True,
)


def _show_error(error: Exception) -> None:
    if isinstance(error, DatabaseConfigurationError):
        st.error("Live ticketing is temporarily unavailable. Please contact the event administrator.")
        return
    if getattr(error, "errno", None) in (1045, 2003, 2005):
        st.error("Live ticketing could not connect right now. Please try again later.")
        return
    if isinstance(error, (ValueError, AuthorizationError)):
        st.error(str(error))
    elif getattr(error, "errno", None) is not None:
        st.error(friendly_database_error(error))
    else:
        st.error("The request could not be completed. No successful result is being reported.")


def _run(action: Any, success_message: str) -> None:
    try:
        action()
        st.success(success_message)
    except Exception as error:
        _show_error(error)


def _actor() -> Actor | None:
    saved = st.session_state.get("staff_actor")
    if not saved:
        return None
    return Actor(saved["user_id"], saved["full_name"], saved["role"])


def _login_panel() -> None:
    with st.sidebar.form("staff_login"):
        st.subheader("Staff sign in")
        email = st.text_input("Staff email")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Sign in", width="stretch")
    if submitted:
        try:
            actor = authenticate(email, password)
            if actor is None:
                st.sidebar.error("Invalid credentials or inactive staff account.")
            else:
                st.session_state.staff_actor = {
                    "user_id": actor.user_id,
                    "full_name": actor.full_name,
                    "role": actor.role,
                }
                st.rerun()
        except Exception as error:
            if isinstance(error, DatabaseConfigurationError):
                message = (
                    "Staff sign-in is temporarily unavailable. "
                    "Please contact the event administrator."
                )
            elif getattr(error, "errno", None) in (1045, 2003, 2005):
                message = "Staff sign-in could not connect right now. Please try again later."
            elif getattr(error, "errno", None) is not None:
                message = friendly_database_error(error)
            else:
                message = str(error)
            st.sidebar.error(message)


@st.fragment(run_every="5s")
def _reservation_countdown(order_id: str, email: str) -> None:
    try:
        seconds = booking.hold_seconds_remaining(order_id, email)
        if seconds is None:
            st.info("This reservation is no longer pending. Refresh to see its latest status.")
            return
        minutes, remaining_seconds = divmod(seconds, 60)
        st.metric("Reservation time remaining", f"{minutes:02d}:{remaining_seconds:02d}")
    except Exception as error:
        _show_error(error)


def _guest_discovery() -> None:
    st.title("Discover concerts")
    st.caption("Browse real inventory from the ConcertHub MySQL database.")
    try:
        concerts = booking.list_public_concerts()
    except Exception as error:
        _show_error(error)
        return
    if not concerts:
        st.info("No concerts are available yet.")
        return

    sale_concerts = [concert for concert in concerts if concert["status"] == "ON_SALE"]
    for concert in concerts:
        with st.container(border=True):
            st.markdown(f"### {concert['title']}")
            st.write(concert["description"] or "Live music, reserved for you.")
            left, middle, right = st.columns(3)
            left.write(f"**Event:** {concert['event_datetime']}")
            middle.write(f"**Status:** {concert['status']}")
            right.write(f"**Maximum per order:** {concert['max_seats_per_order']}")

    if not sale_concerts:
        st.info("There are currently no concerts on sale.")
        return

    concert_by_id = {row["concert_id"]: row for row in sale_concerts}
    concert_id = st.selectbox(
        "Concert", list(concert_by_id),
        format_func=lambda key: concert_by_id[key]["title"],
    )
    try:
        seats = booking.seat_status(concert_id)
    except Exception as error:
        _show_error(error)
        return
    if not seats:
        st.warning("No seats have been configured for this concert.")
        return
    selected_ids = render_arena_seat_picker(
        seats,
        concert_id,
        int(concert_by_id[concert_id]["max_seats_per_order"]),
    )
    with st.form("reserve_seats"):
        customer_name = st.text_input(
            "Full name", key=f"reservation-name-{concert_id}"
        )
        customer_email = st.text_input(
            "Email address", key=f"reservation-email-{concert_id}"
        )
        customer_phone = st.text_input(
            "Phone number",
            placeholder="+905551234567",
            key=f"reservation-phone-{concert_id}",
        )
        submitted = st.form_submit_button(
            "Reserve selected seats",
            type="primary",
            disabled=not selected_ids,
        )
    if submitted:
        try:
            order_id = booking.reserve_seats(
                concert_id, selected_ids, customer_name, customer_email, customer_phone
            )
            st.session_state.pending_order = {
                "order_id": order_id,
                "email": customer_email.strip(),
            }
            st.success("Seats are reserved in MySQL. Complete the clearly labelled training payment below.")
        except Exception as error:
            _show_error(error)

    _checkout_panel()


def _checkout_panel() -> None:
    pending = st.session_state.get("pending_order")
    if not pending:
        return
    try:
        existing_order = booking.guest_order(
            pending["order_id"], pending["email"]
        )
    except Exception as error:
        _show_error(error)
        return
    if existing_order and existing_order["order_status"] == "PAID":
        st.success("Payment successful. Your tickets are ready.")
        render_ticket_cards(existing_order, "checkout")
        return

    st.divider()
    st.subheader("Reservation and payment")
    st.code(pending["order_id"], language=None)
    _reservation_countdown(pending["order_id"], pending["email"])
    st.warning(
        "Training payment only: this simulates a payment result in MySQL. "
        "No card details are collected and no payment provider is contacted."
    )
    if st.button("Start training payment"):
        try:
            status = booking.prepare_training_payment(pending["order_id"])
            if status == "INITIATED":
                st.success("Payment attempt created in MySQL. Choose an outcome below.")
            else:
                st.warning("The reservation expired before a payment could be started.")
        except Exception as error:
            _show_error(error)
    outcome = st.radio(
        "Training payment outcome", ("SUCCESS", "FAILURE"), horizontal=True,
        key="training_payment_outcome",
    )
    if st.button("Record training payment", type="primary"):
        try:
            status = booking.process_training_payment(pending["order_id"], outcome)
            if status == "PAID":
                st.success("Training payment recorded; tickets were created in MySQL.")
                order = booking.guest_order(
                    pending["order_id"], pending["email"]
                )
                if order and order["order_status"] == "PAID" and order["tickets"]:
                    render_ticket_cards(order, "checkout")
                else:
                    st.error(
                        "Payment was recorded, but active tickets could not be loaded. "
                        "Use Find my order to retrieve the confirmation."
                    )
            elif status == "FAILED":
                st.warning("Training payment failure recorded; the order and seats were released.")
            elif status == "LATE_PAYMENT":
                st.warning(
                    "A late training payment was recorded. No ticket was issued; "
                    "an ADMIN must process the LATE_PAYMENT refund."
                )
            else:
                st.warning("The reservation expired before payment; no tickets were issued.")
        except Exception as error:
            _show_error(error)
    st.caption("Order and ticket confirmation are also available using the guest lookup form below.")


def _guest_order_lookup() -> None:
    st.subheader("Order and ticket confirmation")
    with st.form("guest_order_lookup"):
        order_id = st.text_input("Order ID")
        email = st.text_input("Email used for the order")
        submitted = st.form_submit_button("Find my order")
    if submitted:
        try:
            order = booking.guest_order(order_id, email)
            if not order:
                st.error("No order matches that order ID and email.")
                return
            st.write(
                f"**{order['concert_title']}** · **{order['order_status']}** · "
                f"{order['seat_count']} seat(s) · TRY {order['order_total']}"
            )
            if order["tickets"]:
                st.success("Ticket confirmation")
                render_ticket_cards(order, "lookup")
            elif order["order_status"] == "PENDING":
                st.info("Payment is pending. No tickets have been issued.")
            else:
                st.info("No active tickets are available for this order.")
        except Exception as error:
            _show_error(error)


def _render_analytics(actor: Actor) -> None:
    try:
        rows = analytics.dashboard_data(actor)
    except Exception as error:
        _show_error(error)
        return
    frame = pd.DataFrame(rows)
    if frame.empty:
        st.info("No concert sales data is available yet.")
        return
    if frame["title"].astype(str).str.startswith("Acceptance ").any():
        st.info(
            "This isolated test database includes temporary acceptance-test records. "
            "These figures are test data, not real sales."
        )
    numeric = (
        "total_seats", "sold_seats", "held_seats", "available_seats",
        "gross_revenue", "refunded_amount", "net_revenue", "checked_in_count",
    )
    for column in numeric:
        frame[column] = pd.to_numeric(frame[column], errors="coerce").fillna(0)
    totals = frame[list(numeric)].sum()
    occupancy = (
        totals["sold_seats"] / totals["total_seats"] * 100
        if totals["total_seats"] else 0
    )
    metrics = [
        ("Total Revenue", f"TRY {totals['gross_revenue']:,.2f}"),
        ("Net Revenue", f"TRY {totals['net_revenue']:,.2f}"),
        ("Tickets Sold", f"{int(totals['sold_seats']):,}"),
        ("Available Seats", f"{int(totals['available_seats']):,}"),
        ("Held Seats", f"{int(totals['held_seats']):,}"),
        ("Occupancy Rate", f"{occupancy:.1f}%"),
        ("Total Refunds", f"TRY {totals['refunded_amount']:,.2f}"),
    ]
    for start in range(0, len(metrics), 4):
        columns = st.columns(min(4, len(metrics) - start))
        for column, (label, value) in zip(columns, metrics[start:start + 4]):
            column.metric(label, value)
    chart_height = min(900, max(460, 36 * len(frame) + 140))
    revenue = px.bar(
        frame, y="title", x=["gross_revenue", "refunded_amount", "net_revenue"],
        orientation="h", barmode="group", title="Revenue by concert",
        labels={"title": "Concert", "value": "TRY", "variable": "Measure"},
        color_discrete_sequence=["#5b21b6", "#c2410c", "#0f766e"],
    )
    revenue.update_layout(
        height=chart_height,
        font={"color": "#172554", "size": 13},
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        margin={"l": 190, "r": 30, "t": 90, "b": 60},
        legend={"orientation": "h", "y": 1.12, "x": 0},
        hoverlabel={"bgcolor": "#172554", "font": {"color": "#ffffff"}},
    )
    revenue.update_xaxes(title_text="Revenue (TRY)", gridcolor="#e2e8f0", tickformat=",.0f")
    revenue.update_yaxes(
        title_text="",
        autorange="reversed",
        tickfont={"size": 11},
    )
    occupancy_chart = px.bar(
        frame, y="title", x=["sold_seats", "held_seats", "available_seats"],
        orientation="h", barmode="stack", title="Seat occupancy by concert",
        labels={"title": "Concert", "value": "Seats", "variable": "Status"},
        color_discrete_sequence=["#b91c1c", "#b45309", "#15803d"],
    )
    occupancy_chart.update_layout(
        height=chart_height,
        font={"color": "#172554", "size": 13},
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        margin={"l": 190, "r": 30, "t": 90, "b": 60},
        legend={"orientation": "h", "y": 1.12, "x": 0},
        hoverlabel={"bgcolor": "#172554", "font": {"color": "#ffffff"}},
    )
    occupancy_chart.update_xaxes(
        title_text="Seats",
        gridcolor="#e2e8f0",
        rangemode="tozero",
    )
    occupancy_chart.update_yaxes(
        title_text="",
        autorange="reversed",
        tickfont={"size": 11},
    )
    left, right = st.columns(2)
    left.plotly_chart(revenue, width="stretch")
    right.plotly_chart(occupancy_chart, width="stretch")
    st.dataframe(frame, width="stretch", hide_index=True)


def _finance_portal(actor: Actor) -> None:
    st.title("Finance portal")
    refresh, _ = st.columns([1, 5])
    if refresh.button("Refresh live data"):
        st.rerun()
    _render_analytics(actor)
    sales_tab, refunds_tab = st.tabs(["Sales report", "Refund report"])
    with sales_tab:
        try:
            st.dataframe(pd.DataFrame(analytics.dashboard_data(actor)), width="stretch")
        except Exception as error:
            _show_error(error)
    with refunds_tab:
        try:
            st.dataframe(pd.DataFrame(analytics.refund_report(actor)), width="stretch")
        except Exception as error:
            _show_error(error)


def _concert_form(actor: Actor, concert: dict[str, Any] | None = None) -> None:
    is_edit = concert is not None
    prefix = f"edit_{concert['concert_id']}" if concert else "new_concert"
    defaults = concert or {}
    default_now = datetime.now().replace(second=0, microsecond=0)
    event_default = default_now + timedelta(days=30)
    event_default = event_default.replace(hour=20, minute=0)
    doors_default = event_default - timedelta(hours=1)
    sales_end_default = event_default - timedelta(days=1)
    with st.form(prefix):
        title = st.text_input("Title", value=defaults.get("title", ""))
        description = st.text_area("Description", value=defaults.get("description") or "")
        event_date_col, event_time_col = st.columns(2)
        event_date = event_date_col.date_input(
            "Event date",
            value=(defaults.get("event_datetime") or event_default).date(),
            key=f"{prefix}_event_date",
        )
        event_time = event_time_col.time_input(
            "Event time",
            value=(defaults.get("event_datetime") or event_default).time(),
            key=f"{prefix}_event_time",
        )
        doors_date_col, doors_time_col = st.columns(2)
        doors_date = doors_date_col.date_input(
            "Doors open date",
            value=(defaults.get("doors_open_time") or doors_default).date(),
            key=f"{prefix}_doors_date",
        )
        doors_time = doors_time_col.time_input(
            "Doors open time",
            value=(defaults.get("doors_open_time") or doors_default).time(),
            key=f"{prefix}_doors_time",
        )
        sales_start_date_col, sales_start_time_col = st.columns(2)
        sales_start_date = sales_start_date_col.date_input(
            "Sales start date",
            value=(defaults.get("sales_start") or default_now).date(),
            key=f"{prefix}_sales_start_date",
        )
        sales_start_time = sales_start_time_col.time_input(
            "Sales start time",
            value=(defaults.get("sales_start") or default_now).time(),
            key=f"{prefix}_sales_start_time",
        )
        sales_end_date_col, sales_end_time_col = st.columns(2)
        sales_end_date = sales_end_date_col.date_input(
            "Sales end date",
            value=(defaults.get("sales_end") or sales_end_default).date(),
            key=f"{prefix}_sales_end_date",
        )
        sales_end_time = sales_end_time_col.time_input(
            "Sales end time",
            value=(defaults.get("sales_end") or sales_end_default).time(),
            key=f"{prefix}_sales_end_time",
        )
        max_seats = st.number_input(
            "Maximum seats per order", min_value=1, max_value=6,
            value=int(defaults.get("max_seats_per_order", 6)),
        )
        hold_minutes = st.number_input(
            "Reservation hold (minutes)", min_value=1, max_value=60,
            value=int(defaults.get("hold_duration_minutes", 10)),
        )
        refund_text = st.text_area(
            "Refund policy", value=defaults.get("refund_policy_text") or ""
        )
        current_status = defaults.get("status", "DRAFT")
        statuses = ["DRAFT", "ON_SALE", "CLOSED"]
        if current_status == "CANCELLED":
            statuses.append("CANCELLED")
        status = st.selectbox(
            "Status", statuses,
            index=statuses.index(current_status) if current_status in statuses else 0,
            disabled=current_status == "CANCELLED",
        )
        submitted = st.form_submit_button("Save concert", type="primary")
    if submitted:
        values = {
            "title": title.strip(), "description": description.strip() or None,
            "event_datetime": datetime.combine(event_date, event_time),
            "doors_open_time": datetime.combine(doors_date, doors_time),
            "sales_start": datetime.combine(sales_start_date, sales_start_time),
            "sales_end": datetime.combine(sales_end_date, sales_end_time),
            "max_seats_per_order": int(max_seats),
            "hold_duration_minutes": int(hold_minutes),
            "refund_policy_text": refund_text.strip() or None, "status": status,
        }
        try:
            if is_edit:
                admin.update_concert(actor, concert["concert_id"], values)
                st.success("Concert updated in MySQL.")
            else:
                concert_id = admin.create_concert(actor, values)
                st.success(f"Concert {concert_id} created in MySQL.")
        except Exception as error:
            _show_error(error)


def _admin_portal(actor: Actor) -> None:
    st.title("Administration")
    concerts_tab, seats_tab, orders_tab, refunds_tab, delivery_tab, staff_tab, diagnostics_tab = st.tabs(
        [
            "Concerts", "Seats & pricing", "Orders", "Refunds",
            "Ticket delivery", "Staff", "Database Diagnostics",
        ]
    )
    with concerts_tab:
        try:
            concerts = booking.list_concerts()
            st.dataframe(pd.DataFrame(concerts), width="stretch", hide_index=True)
            st.subheader("Create concert")
            _concert_form(actor)
            if concerts:
                selected = st.selectbox(
                    "Select concert to edit or archive",
                    concerts, format_func=lambda row: f"{row['concert_id']} — {row['title']}",
                )
                _concert_form(actor, selected)
                col1, col2 = st.columns(2)
                if col1.button("Cancel concert and initiate full training refunds"):
                    _run(
                        lambda: admin.cancel_concert_and_refund(actor, selected["concert_id"]),
                        "Concert cancelled; pending holds released and eligible paid orders refunded in MySQL.",
                    )
                if col2.button("Delete concert (only when no dependent records exist)"):
                    _run(
                        lambda: admin.delete_concert(actor, selected["concert_id"]),
                        "Concert deleted.",
                    )
        except Exception as error:
            _show_error(error)

    with seats_tab:
        try:
            concerts = booking.list_concerts()
            if concerts:
                selected = st.selectbox(
                    "Concert inventory", concerts,
                    format_func=lambda row: f"{row['concert_id']} — {row['title']}",
                    key="seat_concert",
                )
                rows = admin.list_concert_seats(actor, selected["concert_id"])
                st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
                with st.form("new_seat"):
                    st.subheader("Create a seat and assign it to this concert")
                    block = st.text_input("Block")
                    row_no = st.number_input("Row", min_value=1, step=1)
                    seat_no = st.number_input("Seat number", min_value=1, step=1)
                    x = st.number_input("Map X position", step=1)
                    y = st.number_input("Map Y position", step=1)
                    price = st.number_input("Price (TRY)", min_value=0.0, step=10.0)
                    submitted = st.form_submit_button("Create and assign seat")
                if submitted:
                    try:
                        seat_id = admin.create_seat(
                            actor, block, int(row_no), int(seat_no), int(x), int(y)
                        )
                        admin.add_seat_to_concert(
                            actor, selected["concert_id"], seat_id, price
                        )
                        st.success(f"Seat {seat_id} created and assigned.")
                    except Exception as error:
                        _show_error(error)
                available = [row for row in rows if row["seat_status"] == "AVAILABLE"]
                if available:
                    chosen = st.selectbox(
                        "Available seat to reprice", available,
                        format_func=lambda row: (
                            f"{row['concert_seat_id']} — {row['block']} "
                            f"{row['row_no']}/{row['seat_no']}"
                        ),
                    )
                    new_price = st.number_input("New price (TRY)", min_value=0.0, step=10.0)
                    if st.button("Update seat price"):
                        _run(
                            lambda: admin.set_seat_price(
                                actor, chosen["concert_seat_id"], new_price
                            ),
                            "Seat price updated.",
                        )
                manageable = [
                    row for row in rows
                    if row["seat_status"] in ("AVAILABLE", "BLOCKED")
                ]
                if manageable:
                    chosen = st.selectbox(
                        "Seat to activate or archive", manageable,
                        format_func=lambda row: (
                            f"{row['concert_seat_id']} — {row['block']} "
                            f"{row['row_no']}/{row['seat_no']} ({row['seat_status']})"
                        ),
                        key="seat_archive_select",
                    )
                    activate = chosen["seat_status"] == "BLOCKED"
                    if st.button("Activate seat" if activate else "Archive seat"):
                        _run(
                            lambda: admin.set_seat_active(
                                actor, chosen["concert_seat_id"], activate
                            ),
                            "Seat status updated.",
                        )
        except Exception as error:
            _show_error(error)

    with orders_tab:
        try:
            orders = admin.list_orders(actor)
            st.dataframe(pd.DataFrame(orders), width="stretch", hide_index=True)
        except Exception as error:
            _show_error(error)

    with refunds_tab:
        try:
            orders = admin.list_orders(actor)
            eligible = [row for row in orders if row["payment_status"] == "SUCCESS"]
            if eligible:
                selected = st.selectbox(
                    "Paid order", eligible,
                    format_func=lambda row: (
                        f"{row['order_id']} — {row['concert_title']} — "
                        f"{row['order_status']}"
                    ),
                )
                reason = st.selectbox(
                    "Refund reason",
                    ["CUSTOMER_REQUEST", "CONCERT_CANCELLED", "LATE_PAYMENT"],
                )
                if st.button("Process eligible training refund", type="primary"):
                    _run(
                        lambda: admin.create_refund(actor, selected["order_id"], reason),
                        "Refund policy applied and refund recorded in MySQL. No external provider was contacted.",
                    )
            else:
                st.info("No paid orders are available for refund processing.")
        except Exception as error:
            _show_error(error)

    with delivery_tab:
        st.warning(
            "Training delivery queue only. No email or SMS provider is configured; "
            "queued items remain PENDING and are not represented as sent."
        )
        try:
            orders = admin.list_orders(actor)
            paid = [row for row in orders if row["order_status"] == "PAID"]
            if paid:
                selected = st.selectbox(
                    "Paid order for delivery queue", paid,
                    format_func=lambda row: f"{row['order_id']} — {row['concert_title']}",
                )
                channel = st.selectbox("Channel", ["EMAIL", "SMS"])
                destination = st.text_input(
                    "Destination", value=selected["customer_email"] if channel == "EMAIL" else ""
                )
                if st.button("Queue training delivery"):
                    _run(
                        lambda: admin.create_training_delivery(
                            actor, selected["order_id"], channel, destination
                        ),
                        "Delivery queued in MySQL as PENDING; it has not been sent.",
                    )
            st.dataframe(pd.DataFrame(admin.list_deliveries(actor)), width="stretch")
        except Exception as error:
            _show_error(error)

    with staff_tab:
        try:
            staff = list_staff(actor)
            st.dataframe(pd.DataFrame(staff), width="stretch", hide_index=True)
            with st.form("create_staff"):
                name = st.text_input("Staff full name")
                email = st.text_input("Staff email")
                password = st.text_input("Temporary password (12+ characters)", type="password")
                role = st.selectbox("Role", ["ADMIN", "FINANCE", "GATE_STAFF"])
                submitted = st.form_submit_button("Create staff account")
            if submitted:
                _run(
                    lambda: create_staff(actor, name, email, password, role),
                    "Staff account created with a bcrypt password hash.",
                )
            active_staff = [row for row in staff if row["is_active"]]
            if active_staff:
                target = st.selectbox(
                    "Staff account to deactivate", active_staff,
                    format_func=lambda row: f"{row['full_name']} — {row['role']}",
                )
                if st.button("Deactivate staff account"):
                    _run(
                        lambda: deactivate_staff(actor, target["user_id"]),
                        "Staff account deactivated.",
                    )
        except Exception as error:
            _show_error(error)

    with diagnostics_tab:
        _database_diagnostics(actor)


def _show_gate_result(result: dict[str, Any]) -> None:
    if result["result"] == "VALID":
        st.success(f"Access Granted — {result['serial_no']}. Entry recorded.")
    elif result["result"] == "ALREADY_USED":
        st.error("Ticket Already Used — entry denied and attempt recorded.")
    else:
        detail = result["result"].replace("_", " ").title()
        st.error(f"Invalid Ticket — {detail}. Entry denied and attempt recorded.")


def _validate_gate_value(
    actor: Actor,
    concert_id: int,
    input_method: str,
    value: str,
) -> None:
    try:
        result = gate.validate_ticket(actor, concert_id, input_method, value)
    except Exception as error:
        _show_error(error)
        return
    _show_gate_result(result)


def _validate_gate_qr_image(
    actor: Actor,
    concert_id: int,
    image: Any,
) -> None:
    if image is None:
        st.error("Capture or upload a QR image first.")
        return
    try:
        token = decode_qr_image(image.getvalue())
    except ValueError as error:
        st.error(str(error))
        return
    _validate_gate_value(actor, concert_id, "QR", token)


def _gate_portal(actor: Actor) -> None:
    st.title("Gate staff portal")
    try:
        concerts = booking.list_concerts()
        if not concerts:
            st.info("No concerts found.")
            return
        selected = st.selectbox(
            "Concert admission", concerts,
            format_func=lambda row: f"{row['title']} — {row['event_datetime']}",
        )
        lookup_mode = st.radio(
            "Ticket validation method",
            ["Manual entry", "Camera QR", "Upload QR image"],
            horizontal=True,
        )
        if lookup_mode == "Manual entry":
            with st.form("ticket_scan"):
                method_label = st.radio(
                    "Ticket lookup method",
                    ["QR token", "Ticket serial"],
                    horizontal=True,
                )
                value = st.text_input("QR token or ticket serial")
                submitted = st.form_submit_button(
                    "Validate ticket", type="primary"
                )
            if submitted:
                method = "QR" if method_label == "QR token" else "SERIAL"
                _validate_gate_value(
                    actor, selected["concert_id"], method, value
                )
        elif lookup_mode == "Camera QR":
            camera_image = st.camera_input(
                "Capture the ticket QR code",
                key=f"gate-camera-{selected['concert_id']}",
            )
            if st.button(
                "Scan camera QR code",
                type="primary",
                key=f"gate-camera-scan-{selected['concert_id']}",
            ):
                _validate_gate_qr_image(
                    actor, selected["concert_id"], camera_image
                )
        else:
            qr_image = st.file_uploader(
                "Upload a QR image",
                type=["png", "jpg", "jpeg", "webp"],
                key=f"gate-qr-upload-{selected['concert_id']}",
            )
            if st.button(
                "Scan uploaded QR image",
                type="primary",
                key=f"gate-upload-scan-{selected['concert_id']}",
            ):
                _validate_gate_qr_image(
                    actor, selected["concert_id"], qr_image
                )
        st.subheader("Entry history")
        st.dataframe(
            pd.DataFrame(gate.entry_history(actor, selected["concert_id"])),
            width="stretch", hide_index=True,
        )
    except Exception as error:
        _show_error(error)


def _database_diagnostics(actor: Actor) -> None:
    require_role(actor, "ADMIN")
    st.subheader("Database Diagnostics")
    st.caption("Read-only checks; this section never changes the database schema.")
    try:
        status = schema_status()
    except Exception as error:
        st.error(f"MySQL diagnostics failed: {friendly_database_error(error)}")
        code = getattr(error, "errno", None)
        if code is not None:
            st.caption(f"MySQL error code: {code}")
        if isinstance(error, DatabaseConfigurationError):
            st.caption(str(error))
        elif code is None:
            st.caption(f"{type(error).__name__}: {error}")
        return
    missing = [
        name for group in (status["tables"], status["views"])
        for name, present in group.items() if not present
    ]
    if missing:
        st.error("Required schema objects are missing: " + ", ".join(missing))
    else:
        st.success("Connected to MySQL; required tables and analytics views are present.")
    object_rows = [
        {"Object type": kind, "Object": name, "Present": present}
        for kind, objects in (("Table", status["tables"]), ("View", status["views"]))
        for name, present in objects.items()
    ]
    st.dataframe(pd.DataFrame(object_rows), width="stretch", hide_index=True)
    if not status["masked_views"]:
        st.warning("No masked views detected: coordinate PII-masking views with the Database Designer.")
    if not status["gapless_document_tables"]:
        st.warning(
            "Gapless document-numbering tables are absent: coordinate this pending design "
            "with the Database Designer; this app does not alter the schema."
        )
    if status["expiry_event"] is False:
        st.warning("The stale-order expiry event is not visible in this database.")
    elif status["expiry_event"] is None:
        st.info(
            "The application account cannot inspect MySQL events. "
            "The DBA must verify the stale-order expiry event."
        )
    if status["event_scheduler"] != "ON":
        st.warning(
            "MySQL event_scheduler is not ON. Automatic hold expiry requires the DBA to enable it."
        )


st.sidebar.markdown("<div class='brand'>🎵 ConcertHub</div>", unsafe_allow_html=True)
st.sidebar.caption("Smart concert ticketing")
actor = _actor()
if actor:
    st.sidebar.success(f"{actor.full_name} · {actor.role}")
    if st.sidebar.button("Sign out"):
        del st.session_state["staff_actor"]
        st.rerun()
else:
    _login_panel()

pages = ["Concert discovery", "Find my order"]
if actor is None:
    pages.append("Staff sign in")
elif actor.role == "ADMIN":
    pages.append("Admin portal")
elif actor.role == "FINANCE":
    pages.append("Finance portal")
elif actor.role == "GATE_STAFF":
    pages.append("Gate staff portal")
page = st.sidebar.radio("Navigation", pages)

if page == "Concert discovery":
    _guest_discovery()
elif page == "Find my order":
    _guest_order_lookup()
elif page == "Admin portal" and actor:
    _admin_portal(actor)
elif page == "Finance portal" and actor:
    _finance_portal(actor)
elif page == "Gate staff portal" and actor:
    _gate_portal(actor)
else:
    st.title("Staff access")
    st.info("Sign in using a staff account provisioned by an administrator.")
