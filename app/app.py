"""English-language Streamlit application for ConcertHub."""

import base64
from decimal import Decimal
from html import escape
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
from app.services.artwork import save_concert_image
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
from app.views.arena import (
    render_admin_seat_map,
    render_arena_seat_picker,
    seat_row_label,
    ticket_category,
)
from app.views.home import FALLBACK_IMAGE, concert_image_path, render_home
from app.views.tickets import render_ticket_cards

st.set_page_config(
    page_title="ConcertHub | Smart Ticketing",
    page_icon="🎵",
    layout="wide",
)

THEME_CSS = (Path(__file__).resolve().parent / "assets" / "theme.css").read_text(
    encoding="utf-8"
)
st.markdown(f"<style>{THEME_CSS}</style>", unsafe_allow_html=True)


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


def _logo_data_uri() -> str:
    logo_path = Path(__file__).resolve().parent / "assets" / "images" / "concerthub-logo.svg"
    logo_data = base64.b64encode(logo_path.read_bytes()).decode("ascii")
    return f"data:image/svg+xml;base64,{logo_data}"


def _login_panel() -> None:
    logo_uri = _logo_data_uri()
    with st.container(key="auth-card"):
        st.markdown(
            "<div class='auth-brand'>"
            f"<img src='{logo_uri}' alt='ConcertHub logo'/>"
            "<span>ConcertHub</span></div>"
            "<h1 class='auth-heading'>Welcome back</h1>"
            "<p class='auth-copy'>Sign in to your staff workspace.</p>",
            unsafe_allow_html=True,
        )
        with st.form("staff_login"):
            email = st.text_input("Email", key="staff-login-email")
            password = st.text_input(
                "Password",
                type="password",
                key="staff-login-password",
            )
            submitted = st.form_submit_button(
                "Sign In",
                type="primary",
                width="stretch",
            )
        if submitted:
            try:
                actor = authenticate(email, password)
                if actor is None:
                    st.error("We couldn't verify those details. Please try again.")
                else:
                    st.session_state.staff_actor = {
                        "user_id": actor.user_id,
                        "full_name": actor.full_name,
                        "role": actor.role,
                    }
                    st.session_state["main_navigation"] = {
                        "ADMIN": "Admin portal",
                        "FINANCE": "Finance portal",
                        "GATE_STAFF": "Gate staff portal",
                    }[actor.role]
                    st.success("Signed in successfully. Opening your workspace…")
                    st.rerun()
            except Exception as error:
                _show_error(error)

        st.markdown(
            "<p class='auth-account-note'>"
            "Customer accounts are not required for ticket purchases."
            "</p>",
            unsafe_allow_html=True,
        )
        if st.button(
            "Continue as Guest",
            key="guest-checkout-from-login",
            width="stretch",
        ):
            st.session_state["main_navigation"] = "Concert discovery"
            st.rerun()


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
    try:
        concerts = booking.list_public_concerts()
    except Exception as error:
        _show_error(error)
        return
    clicked_concert_id = render_home(concerts)
    if clicked_concert_id is not None:
        st.session_state["selected_concert_id"] = clicked_concert_id

    concerts_by_id = {int(row["concert_id"]): row for row in concerts}
    selected_id = st.session_state.get("selected_concert_id")
    if selected_id not in concerts_by_id:
        st.session_state.pop("selected_concert_id", None)
        selected_id = None
    if selected_id is None:
        _checkout_panel()
        return

    concert = concerts_by_id[selected_id]
    st.info(
        "Refund eligibility is calculated by the database: "
        "100% from 168+ hours, 50% from 48-167 hours, "
        "0% within 48 hours, and 100% for cancelled concerts."
    )
    st.markdown(
        f"""
        <div class="home-section-heading">
          <div>
            <h2>{escape(str(concert['title']))}</h2>
            <p>Select your seats for this live event.</p>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("← Back to upcoming concerts", key="back-to-concerts"):
        st.session_state.pop("selected_concert_id", None)
        st.session_state.pop(f"reservation-form-open-{selected_id}", None)
        st.rerun()
    try:
        seats = booking.seat_status(selected_id)
    except Exception as error:
        _show_error(error)
        return
    if not seats:
        st.warning("No seats have been configured for this concert.")
        return
    selected_ids = render_arena_seat_picker(
        seats,
        selected_id,
        int(concert["max_seats_per_order"]),
    )
    reservation_form_key = f"reservation-form-open-{selected_id}"
    if st.session_state.get(reservation_form_key):
        with st.form("reserve_seats"):
            customer_name = st.text_input(
                "Full name", key=f"reservation-name-{selected_id}"
            )
            customer_email = st.text_input(
                "Email address", key=f"reservation-email-{selected_id}"
            )
            customer_phone = st.text_input(
                "Phone number",
                placeholder="+905551234567",
                key=f"reservation-phone-{selected_id}",
            )
            submitted = st.form_submit_button(
                "Reserve selected seats",
                type="primary",
                disabled=not selected_ids,
            )
        if submitted:
            try:
                order_id = booking.reserve_seats(
                    selected_id, selected_ids, customer_name, customer_email, customer_phone
                )
                concert_index = next(
                    (
                        index
                        for index, row in enumerate(concerts)
                        if int(row["concert_id"]) == selected_id
                    ),
                    0,
                )
                image_path = concert_image_path(selected_id, concert_index)
                seat_details = [
                    {
                        "block": str(seat["block"]),
                        "row_no": int(seat["row_no"]),
                        "row_label": seat_row_label(int(seat["row_no"])),
                        "seat_no": int(seat["seat_no"]),
                        "category": ticket_category(str(seat["block"])),
                        "price": str(seat["price"]),
                    }
                    for seat in seats
                    if int(seat["concert_seat_id"]) in selected_ids
                ]
                st.session_state.pending_order = {
                    "order_id": order_id,
                    "email": customer_email.strip(),
                    "concert_title": str(concert["title"]),
                    "event_datetime": concert["event_datetime"],
                    "image_path": str(image_path),
                    "seat_details": seat_details,
                }
                st.session_state.pop(reservation_form_key, None)
                st.success("Seats are reserved in MySQL. Continue to the ConcertHub Pay test mode.")
            except Exception as error:
                _show_error(error)

    _checkout_panel()


def _render_checkout_progress(current_step: int) -> None:
    steps = ("Seat Selection", "Payment", "Ticket")
    markup = ['<div class="checkout-progress" aria-label="Checkout progress">']
    for index, label in enumerate(steps, start=1):
        state = "complete" if index < current_step else (
            "current" if index == current_step else "upcoming"
        )
        marker = "✓" if state == "complete" else f"{index:02d}"
        markup.append(
            f'<div class="checkout-step {state}">'
            f'<span class="checkout-step-marker">{marker}</span>'
            f'<span class="checkout-step-label">{escape(label)}</span>'
            "</div>"
        )
        if index < len(steps):
            connector = "complete" if index < current_step else ""
            markup.append(f'<span class="checkout-connector {connector}"></span>')
    markup.append("</div>")
    st.markdown("".join(markup), unsafe_allow_html=True)


def _render_checkout_summary(pending: dict[str, Any], order: dict[str, Any] | None) -> None:
    order = order or {}
    title = str(
        order.get("concert_title")
        or pending.get("concert_title")
        or "Concert"
    )
    event_time = order.get("event_datetime") or pending.get("event_datetime")
    event_label = (
        event_time.strftime("%A, %d %B %Y · %H:%M")
        if hasattr(event_time, "strftime")
        else "Event date not available"
    )
    image_path = Path(str(pending.get("image_path") or FALLBACK_IMAGE))
    if not image_path.is_file():
        image_path = FALLBACK_IMAGE
    seat_details = order.get("tickets") or pending.get("seat_details") or []
    seat_rows = []
    for seat in seat_details:
        block = str(seat.get("block") or "—")
        row_no = int(seat["row_no"])
        row_label = str(
            seat.get("row_label") or seat_row_label(row_no)
        )
        seat_no = int(seat["seat_no"])
        category = str(seat.get("category") or ticket_category(block))
        price_value = seat.get("price", seat.get("price_paid"))
        price_label = (
            f"TRY {Decimal(str(price_value)):,.2f}"
            if price_value is not None
            else "Price unavailable"
        )
        seat_rows.append(
            '<div class="checkout-seat-row">'
            "<div>"
            f"<strong>{escape(block)} · Row {escape(row_label)} · Seat {seat_no}</strong>"
            f"<small>{escape(category)}</small>"
            "</div>"
            f"<strong>{escape(price_label)}</strong>"
            "</div>"
        )
    seats_markup = "".join(seat_rows) or (
        '<p class="checkout-empty-seats">Seat details are unavailable in this session.</p>'
    )
    order_total = order.get("order_total")
    total_label = (
        f"TRY {Decimal(str(order_total)):,.2f}"
        if order_total is not None
        else "Amount unavailable"
    )
    seat_count = int(order.get("seat_count") or len(seat_details))
    order_id = pending.get("order_id") or order.get("order_id")

    with st.container(key="checkout-order-card", border=True):
        image_column, event_column = st.columns([0.85, 1.65], vertical_alignment="center")
        with image_column:
            st.image(str(image_path), width="stretch")
        with event_column:
            st.markdown(
                f"""
                <p class="checkout-eyebrow">ORDER SUMMARY · {seat_count} TICKET(S)</p>
                <h3 class="checkout-event-title">{escape(title)}</h3>
                <p class="checkout-event-date">{escape(event_label)}</p>
                <p class="checkout-artist-note">
                  Concert artwork is illustrative.
                </p>
                """,
                unsafe_allow_html=True,
            )
            if order_id:
                st.caption(f"Order ID: {order_id}")
            st.info(
                "Refund eligibility is calculated by the database "
                "according to BR-08."
            )
        st.markdown(
            f'<div class="checkout-seat-list">{seats_markup}</div>'
            '<div class="checkout-total-row">'
            "<span>Total payment</span>"
            f"<strong>{escape(total_label)}</strong>"
            "</div>",
            unsafe_allow_html=True,
        )


def _render_mock_payment(pending: dict[str, Any]) -> None:
    details = booking.mock_payment_details(pending["order_id"], pending["email"])
    with st.container(key="checkout-payment-card", border=True):
        st.markdown(
            """
            <p class="checkout-eyebrow">STEP 2 OF 3</p>
            <h3 class="checkout-payment-title">ConcertHub Pay – Test Mode</h3>
            <div class="checkout-training-note">
              <strong>Mock payment only</strong>
              <span>This simulates a result in MySQL. No card details are requested
              and no real payment provider is contacted.</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if details:
            st.markdown(
                "<div class='checkout-order-reference'>"
                "<span>ORDER NUMBER</span>"
                f"<strong>{escape(str(details['order_id']))}</strong>"
                "</div>",
                unsafe_allow_html=True,
            )
            st.write(f"**Customer:** {escape(details['customer_name'])}")
            st.write(f"**Email:** {escape(details['customer_email'])}")
            seat_labels = [
                f"{seat['block']} · Row {seat_row_label(int(seat['row_no']))}"
                f"{seat['seat_no']}"
                for seat in details.get("seats", [])
            ]
            st.write(
                "**Reserved seats:** "
                + (", ".join(seat_labels) if seat_labels else "No held seats")
            )
            st.markdown(
                "<div class='checkout-total-row'>"
                "<span>Total payment</span>"
                f"<strong>TRY {Decimal(str(details['order_total'])):,.2f}</strong>"
                "</div>",
                unsafe_allow_html=True,
            )
        st.markdown(
            '<div class="checkout-order-reference">'
            "<span>TEST CONVERSATION</span>"
            f"<strong>{escape(str((details or {}).get('conversation_id') or 'Not created yet'))}</strong>"
            "</div>",
            unsafe_allow_html=True,
        )
        _reservation_countdown(pending["order_id"], pending["email"])
        if st.button("Create test payment", key="start-mock-payment"):
            try:
                status = booking.prepare_mock_payment(pending["order_id"])
                if status == "INITIATED":
                    st.success("Payment attempt created in MySQL. Choose an outcome below.")
                    st.rerun()
                else:
                    st.warning("The reservation expired before a payment could be started.")
            except Exception as error:
                _show_error(error)
        pay_column, reject_column = st.columns(2)
        with pay_column:
            pay_clicked = st.button(
                "Pay",
                type="primary",
                key="mock-payment-pay",
                width="stretch",
            )
        with reject_column:
            reject_clicked = st.button(
                "Reject",
                key="mock-payment-reject",
                width="stretch",
            )
        if pay_clicked or reject_clicked:
            outcome = "SUCCESS" if pay_clicked else "FAILURE"
            try:
                status = booking.process_mock_payment(pending["order_id"], outcome)
                if status == "PAID":
                    st.session_state["checkout_success_order_id"] = pending["order_id"]
                    st.rerun()
                elif status == "LATE_REFUND":
                    st.warning(
                        "Late payment recorded as SUCCESS and refunded; "
                        "no ticket was issued."
                    )
                elif status == "FAILED":
                    st.warning(
                        "Mock payment declined. The order was FAILED and reserved seats were released."
                    )
                else:
                    st.warning("The reservation expired; no tickets were issued.")
            except Exception as error:
                _show_error(error)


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
        _render_checkout_progress(3)
        _render_checkout_summary(pending, existing_order)
        if st.session_state.get("checkout_success_order_id") == pending["order_id"]:
            st.session_state.pop("checkout_success_order_id", None)
            st.success(
                "Payment successful. Your tickets are displayed below and available for PDF download (simulation)."
            )
        else:
            st.success(
                "Payment successful. Your tickets are displayed below and available for PDF download (simulation)."
            )
        order_id = str(pending["order_id"])
        st.info(
            f"Your order ID: {order_id}. Save it: you need it, with your email, "
            "to find your tickets later."
        )
        st.code(order_id, language=None)
        try:
            channels = set(booking.delivery_channels(order_id))
            channel_names = [
                label
                for channel, label in (("EMAIL", "e-mail"), ("SMS", "SMS"))
                if channel in channels
            ]
            if channel_names:
                if len(channel_names) == 1:
                    delivery_channels_text = channel_names[0]
                else:
                    delivery_channels_text = (
                        f"{channel_names[0]} and {channel_names[1]}"
                    )
                st.success(
                    f"Your tickets were sent to your {delivery_channels_text} "
                    "(simulation). No real e-mail or SMS is sent in this demo version."
                )
        except Exception as error:
            _show_error(error)
        render_ticket_cards(existing_order, "checkout")
        return

    st.markdown("## Checkout")
    _render_checkout_progress(2)
    summary_column, payment_column = st.columns([1.15, 0.9], gap="large")
    with summary_column:
        _render_checkout_summary(pending, existing_order)
    with payment_column:
        _render_mock_payment(pending)


def _guest_order_lookup() -> None:
    st.subheader("Order and ticket confirmation")
    search_mode = st.radio(
        "Find your order using",
        ("Order ID + Email", "Email + phone number", "Email + ticket number"),
        horizontal=True,
        key="guest-order-search-mode",
        on_change=lambda: st.session_state.pop("guest-order-search-results", None),
    )
    with st.form("guest_order_lookup"):
        email = st.text_input("Email used for the order")
        if search_mode == "Order ID + Email":
            order_id = st.text_input("Order ID")
        elif search_mode == "Email + phone number":
            phone = st.text_input("Phone number used for the order")
        else:
            serial_no = st.text_input("Ticket number (serial)")
        submitted = st.form_submit_button("Find my order")
    if submitted:
        try:
            if search_mode == "Order ID + Email":
                order_ids = [order_id.strip()] if order_id.strip() else []
            elif search_mode == "Email + phone number":
                order_ids = booking.guest_orders_by_phone(email, phone)
            else:
                matched_order_id = booking.guest_order_by_ticket(email, serial_no)
                order_ids = [matched_order_id] if matched_order_id else []
            orders = [
                order
                for matched_order_id in order_ids
                if (
                    order := booking.guest_order(matched_order_id, email)
                ) is not None
            ]
            st.session_state["guest-order-search-results"] = orders
        except Exception as error:
            _show_error(error)
            return

    orders = st.session_state.get("guest-order-search-results")
    if orders is None:
        return
    if not orders:
        st.error("No order matches the supplied details.")
        return
    if len(orders) > 1:
        order = st.selectbox(
            "Matching orders",
            orders,
            format_func=lambda match: (
                f"{match['concert_title']} · {match['order_status']} · "
                f"TRY {match['order_total']}"
            ),
        )
    else:
        order = orders[0]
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
        ("Historical Refunds", f"TRY {totals['refunded_amount']:,.2f}"),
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
    analytics_tab, orders_tab, deliveries_tab = st.tabs(
        ["Analytics", "Orders (masked)", "Deliveries (masked)"]
    )
    with analytics_tab:
        _render_analytics(actor)
        try:
            st.dataframe(pd.DataFrame(analytics.dashboard_data(actor)), width="stretch")
        except Exception as error:
            _show_error(error)
    with orders_tab:
        st.caption(
            "Personal data is masked in line with KVKK. Finance cannot see full "
            "names, e-mails or phone numbers."
        )
        try:
            st.dataframe(
                pd.DataFrame(analytics.masked_orders(actor)),
                width="stretch",
                hide_index=True,
            )
        except Exception as error:
            _show_error(error)
    with deliveries_tab:
        st.caption(
            "Personal data is masked in line with KVKK. Finance cannot see full "
            "names, e-mails or phone numbers."
        )
        try:
            st.dataframe(
                pd.DataFrame(analytics.masked_deliveries(actor)),
                width="stretch",
                hide_index=True,
            )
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
        st.info(
            "Refund eligibility follows BR-08: 100% at 168+ hours, "
            "50% at 48-167 hours, 0% within 48 hours."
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
            "refund_policy_text": admin.REFUND_POLICY, "status": status,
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


def _concert_artwork_panel(
    actor: Actor,
    concert: dict[str, Any],
    concert_index: int,
) -> None:
    concert_id = int(concert["concert_id"])
    st.subheader("Concert artwork")
    image_path = concert_image_path(concert_id, concert_index)
    st.image(str(image_path), width="stretch")
    st.caption(
        "Upload a concert image (JPG, PNG, or WEBP; up to 5 MB). "
        "The image is stored on this application host and is not written to MySQL."
    )
    uploaded_image = st.file_uploader(
        "Choose image",
        type=["jpg", "jpeg", "png", "webp"],
        key=f"concert-artwork-{concert_id}",
    )
    if st.button(
        "Save concert image",
        key=f"save-concert-artwork-{concert_id}",
        disabled=uploaded_image is None,
    ):
        try:
            if uploaded_image is None:
                raise ValueError("Choose an image before saving.")
            save_concert_image(actor, concert_id, uploaded_image.getvalue())
            st.success("Concert image saved for this event.")
            st.rerun()
        except Exception as error:
            _show_error(error)


def _admin_seat_pricing(actor: Actor, concert: dict[str, Any]) -> None:
    concert_id = int(concert["concert_id"])
    inventory = admin.list_arena_inventory(actor, concert_id)
    assigned = [
        row for row in inventory
        if row["concert_seat_id"] is not None
    ]
    available = [
        row for row in assigned
        if row["seat_status"] == "AVAILABLE"
    ]
    available_prices = [Decimal(str(row["price"])) for row in available]
    configured_column, available_column, starting_column = st.columns(3)
    configured_column.metric("Seats configured", len(assigned))
    available_column.metric("Available seats", len(available))
    starting_column.metric(
        "Public starting price",
        f"TRY {min(available_prices):,.2f}" if available_prices else "Unavailable",
    )
    st.caption(
        "The starting price is the lowest available seat price; prices are managed per seat."
    )

    map_column, editor_column = st.columns([4, 1.35], gap="medium")
    with map_column:
        selected_positions, _ = render_admin_seat_map(inventory, concert_id)

    with editor_column:
        with st.container(border=True):
            st.subheader("Seat pricing")
            if not selected_positions:
                st.info(
                    "Click a block label to select its configurable seats, or click "
                    "individual chairs to select them."
                )
            else:
                st.markdown(f"**{len(selected_positions)} seats selected**")
                labels = [
                    (
                        f"{seat['block']} · "
                        f"{seat_row_label(int(seat['row_no']))}{seat['seat_no']}"
                    )
                    for seat in selected_positions
                ]
                visible_labels = ", ".join(labels[:10])
                if len(labels) > 10:
                    visible_labels += f" and {len(labels) - 10} more"
                st.caption(visible_labels)

                current_prices = [
                    Decimal(str(seat["price"]))
                    for seat in selected_positions
                    if seat["seat_id"] is not None
                ]
                initial_price = (
                    float(current_prices[0])
                    if current_prices
                    and len(current_prices) == len(selected_positions)
                    and len(set(current_prices)) == 1
                    else 0.0
                )
                fingerprint_key = f"admin-arena-price-selection-{concert_id}"
                price_key = f"admin-arena-batch-price-{concert_id}"
                fingerprint = tuple(sorted(
                    seat["admin_token"] for seat in selected_positions
                ))
                if st.session_state.get(fingerprint_key) != fingerprint:
                    st.session_state[price_key] = initial_price
                    st.session_state[fingerprint_key] = fingerprint
                if current_prices:
                    st.caption(
                        "Current price varies across selected seats."
                        if len(set(current_prices)) > 1
                        else f"Current assigned-seat price · TRY {current_prices[0]:,.2f}"
                    )
                price = st.number_input(
                    "Price per selected seat (TRY)",
                    min_value=0.0,
                    step=10.0,
                    key=price_key,
                )
                if st.button(
                    f"Apply price to {len(selected_positions)} seat(s)",
                    key=f"apply-arena-price-{concert_id}",
                    type="primary",
                    width="stretch",
                ):
                    operations = []
                    for seat in selected_positions:
                        if seat["seat_id"] is not None:
                            operations.append(
                                {
                                    "kind": "REPRICE",
                                    "concert_seat_id": seat["seat_id"],
                                }
                            )
                        elif seat["physical_seat_id"] is not None:
                            operations.append(
                                {
                                    "kind": "ASSIGN",
                                    "seat_id": seat["physical_seat_id"],
                                }
                            )
                        else:
                            operations.append(
                                {
                                    "kind": "CREATE",
                                    "block": seat["zone"],
                                    "row_no": int(seat["row_no"]),
                                    "seat_no": int(seat["seat_no"]),
                                    "pos_x": int(round(float(seat["x"]))),
                                    "pos_y": int(round(float(seat["y"]))),
                                }
                            )
                    try:
                        admin.apply_arena_seat_price(
                            actor, concert_id, operations, price
                        )
                        st.success(
                            f"Price applied to {len(selected_positions)} seat(s) in MySQL."
                        )
                        st.rerun()
                    except Exception as error:
                        _show_error(error)

    with st.expander("Inventory details and seat maintenance"):
        if assigned:
            st.dataframe(pd.DataFrame(assigned), width="stretch", hide_index=True)
        else:
            st.info("No seats are assigned to this concert yet.")
        manageable = [
            row for row in assigned
            if row["seat_status"] in ("AVAILABLE", "BLOCKED")
        ]
        if manageable:
            chosen = st.selectbox(
                "Seat to activate or archive",
                manageable,
                format_func=lambda row: (
                    f"{row['concert_seat_id']} — {row['block']} "
                    f"{row['row_no']}/{row['seat_no']} ({row['seat_status']})"
                ),
                key=f"seat-archive-{concert_id}",
            )
            activate = chosen["seat_status"] == "BLOCKED"
            if st.button(
                "Activate seat" if activate else "Archive seat",
                key=f"seat-archive-action-{concert_id}",
            ):
                _run(
                    lambda: admin.set_seat_active(
                        actor, chosen["concert_seat_id"], activate
                    ),
                    "Seat status updated.",
                )


def _admin_portal(actor: Actor) -> None:
    st.title("Administration")
    st.caption(
        "Concerts with preserved acceptance-test orders or entry logs are hidden "
        "from concert and seat management. Their orders and gate history remain available."
    )
    concerts_tab, seats_tab, orders_tab, refunds_tab, deliveries_tab, staff_tab, diagnostics_tab = st.tabs(
        [
            "Concerts", "Seats & pricing", "Orders", "Refunds", "Ticket deliveries",
            "Staff", "Database Diagnostics",
        ]
    )
    with concerts_tab:
        try:
            concerts = booking.list_concerts(include_acceptance=False)
            st.dataframe(pd.DataFrame(concerts), width="stretch", hide_index=True)
            st.subheader("Create concert")
            _concert_form(actor)
            if concerts:
                selected = st.selectbox(
                    "Select concert to edit or archive",
                    concerts, format_func=lambda row: f"{row['concert_id']} — {row['title']}",
                )
                _concert_form(actor, selected)
                selected_index = next(
                    (
                        index for index, row in enumerate(concerts)
                        if int(row["concert_id"]) == int(selected["concert_id"])
                    ),
                    0,
                )
                _concert_artwork_panel(actor, selected, selected_index)
                col1, col2 = st.columns(2)
                if col1.button("Cancel concert"):
                    _run(
                        lambda: admin.cancel_concert(actor, selected["concert_id"]),
                        "Concert cancelled and pending holds released. Paid orders and payments were not changed.",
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
            concerts = booking.list_concerts(include_acceptance=False)
            if concerts:
                selected = st.selectbox(
                    "Concert inventory", concerts,
                    format_func=lambda row: f"{row['concert_id']} — {row['title']}",
                    key="seat_concert",
                )
                _admin_seat_pricing(actor, selected)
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
            eligible = admin.eligible_refunds(actor)
            st.subheader("Eligible refunds")
            if eligible:
                st.dataframe(pd.DataFrame(eligible), width="stretch", hide_index=True)
                selected_refund = st.selectbox(
                    "Order to refund",
                    eligible,
                    format_func=lambda row: (
                        f"{row['order_id']} — TRY {Decimal(str(row['eligible_amount'])):,.2f}"
                    ),
                    key="refund-order-selection",
                )
                if st.button("Initiate refund", type="primary", key="initiate-refund"):
                    refund_id = admin.initiate_refund(actor, selected_refund["order_id"])
                    st.success(
                        f"Refund {refund_id} created with status INITIATED."
                    )
                    st.rerun()
            else:
                st.info("No eligible paid orders are currently available.")

            history = admin.refund_history(actor)
            st.subheader("Refund history")
            if history:
                st.dataframe(pd.DataFrame(history), width="stretch", hide_index=True)
                initiated = [row for row in history if row["status"] == "INITIATED"]
                if initiated:
                    selected_initiated = st.selectbox(
                        "Initiated refund",
                        initiated,
                        format_func=lambda row: (
                            f"Refund {row['refund_id']} — TRY "
                            f"{Decimal(str(row['amount'])):,.2f}"
                        ),
                        key="complete-refund-selection",
                    )
                    if st.button("Complete successful refund", key="complete-refund"):
                        refund_no = admin.complete_refund(
                            actor, int(selected_initiated["refund_id"])
                        )
                        st.success(
                            f"Refund completed. Database-generated refund number: {refund_no}"
                        )
                        st.rerun()
        except Exception as error:
            _show_error(error)

    with deliveries_tab:
        try:
            orders = admin.list_orders(actor)
            paid_orders = [
                row for row in orders
                if row["order_status"] == "PAID"
            ]
            st.subheader("Simulated ticket delivery")
            if paid_orders:
                selected_order = st.selectbox(
                    "Paid order",
                    paid_orders,
                    format_func=lambda row: (
                        f"{row['order_id']} — {row['concert_title']} "
                        f"({row['customer_email']})"
                    ),
                    key="delivery-resend-order",
                )
                channels = st.multiselect(
                    "Channels",
                    ["EMAIL", "SMS"],
                    default=["EMAIL", "SMS"],
                )
                if st.button("Resend", key="delivery-resend"):
                    created = admin.resend_tickets(
                        actor, selected_order["order_id"], tuple(channels)
                    )
                    st.success(
                        f"{created} new simulated delivery record(s) created."
                    )
                    st.rerun()
            else:
                st.info("No paid orders are available for ticket resend.")
            history = admin.delivery_history(actor)
            if history:
                st.dataframe(pd.DataFrame(history), width="stretch", hide_index=True)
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


actor = _actor()
if actor:
    st.sidebar.success(f"{actor.full_name} · {actor.role}")
    if st.sidebar.button("Sign out"):
        del st.session_state["staff_actor"]
        st.rerun()
else:
    st.sidebar.caption("Staff sign in is available from the top navigation.")

pages = ["Concert discovery", "Find my order"]
if actor is None:
    pages.append("Staff sign in")
elif actor.role == "ADMIN":
    pages.append("Admin portal")
elif actor.role == "FINANCE":
    pages.append("Finance portal")
elif actor.role == "GATE_STAFF":
    pages.append("Gate staff portal")

with st.container(key="main-navigation"):
    navigation_columns = st.columns(
        [2] + [1.35] * len(pages),
        vertical_alignment="center",
    )
    brand_column = navigation_columns[0]
    with brand_column:
        logo_uri = _logo_data_uri()
        st.markdown(
            "<div class='brand-lockup'>"
            f"<img src='{logo_uri}' alt='ConcertHub logo'/>"
            "<span>ConcertHub</span></div>",
            unsafe_allow_html=True,
        )
    if st.session_state.get("main_navigation") not in pages:
        st.session_state["main_navigation"] = pages[0]
    page = st.session_state["main_navigation"]
    for column, page_option in zip(navigation_columns[1:], pages):
        label = {
            "Concert discovery": "Discover",
            "Find my order": "My Orders",
            "Staff sign in": "Staff Sign In",
            "Admin portal": "Admin",
            "Finance portal": "Finance",
            "Gate staff portal": "Gate Staff",
        }[page_option]
        with column:
            if st.button(
                label,
                key=f"nav-{page_option.lower().replace(' ', '-')}",
                type="primary" if page == page_option else "secondary",
                width="stretch",
            ):
                st.session_state["main_navigation"] = page_option
                st.rerun()

if page == "Concert discovery":
    _guest_discovery()
elif page == "Find my order":
    _guest_order_lookup()
elif page == "Staff sign in" and actor is None:
    _login_panel()
elif page == "Admin portal" and actor:
    _admin_portal(actor)
elif page == "Finance portal" and actor:
    _finance_portal(actor)
elif page == "Gate staff portal" and actor:
    _gate_portal(actor)
else:
    st.title("Staff access")
    st.info("Sign in using a staff account provisioned by an administrator.")
