"""Customer-facing digital ticket cards and PDF download."""

from typing import Any

import streamlit as st

from app.services.tickets import (
    TICKET_ENTRY_NOTICE,
    build_ticket_pdf,
    create_qr_image,
)
from app.views.arena import seat_row_label, ticket_category


def render_ticket_cards(order: dict[str, Any], key_suffix: str) -> None:
    tickets = [
        {
            **ticket,
            "row_label": seat_row_label(int(ticket["row_no"])),
            "category": ticket_category(str(ticket["block"])),
        }
        for ticket in order["tickets"]
    ]
    if not tickets:
        st.info("No active tickets are available for this order.")
        return

    pdf_order = {**order, "tickets": tickets}
    st.markdown("#### Your digital tickets")
    st.warning(TICKET_ENTRY_NOTICE)
    for ticket_number, ticket in enumerate(tickets, start=1):
        with st.container(border=True):
            details, code = st.columns([3, 1.2], gap="medium")
            with details:
                st.markdown("**ConcertHub · Digital ticket**")
                st.markdown(f"### {order['concert_title']}")
                st.write(
                    f"**Date:** {order['event_datetime']:%A, %d %B %Y · %H:%M}"
                )
                st.write(f"**Customer:** {order['customer_name']}")
                st.write(
                    f"**Block:** {ticket['block']} · "
                    f"**Row:** {ticket['row_label']} · "
                    f"**Seat:** {ticket['seat_no']}"
                )
                st.write(f"**Category:** {ticket['category']}")
                st.write(f"**Price:** TRY {ticket['price_paid']:,.2f}")
                st.write(f"**Order ID:** {order['order_id']}")
                st.write(f"**Ticket number:** {ticket['serial_no']}")
            with code:
                st.image(
                    create_qr_image(str(ticket["qr_token"])),
                    caption=f"Ticket {ticket_number} QR code",
                    width=160,
                )

    st.download_button(
        "Download Ticket PDF",
        data=build_ticket_pdf(pdf_order),
        file_name=f"ConcertHub-{order['order_id'][:8]}.pdf",
        mime="application/pdf",
        key=f"ticket-pdf-{key_suffix}-{order['order_id']}",
    )
