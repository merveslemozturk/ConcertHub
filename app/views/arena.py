"""Live MySQL inventory rendered as an interactive SVG arena."""

import math
import re
from decimal import Decimal
from html import escape
from pathlib import Path
from typing import Any

import streamlit as st
import streamlit.components.v1 as components

MAX_VENUE_CAPACITY = 500

FRONT_ZONES = ("001", "002", "003")
MIDDLE_ZONES = ("004", "005", "006")
LEFT_ZONES = ("L1", "L2", "L3")
RIGHT_ZONES = ("R1", "R2", "R3")
REAR_ZONES = tuple(f"B{number}" for number in range(1, 9))
ZONE_ORDER = FRONT_ZONES + MIDDLE_ZONES + LEFT_ZONES + RIGHT_ZONES + REAR_ZONES

ZONE_CATEGORY = {
    **dict.fromkeys(FRONT_ZONES, "VIP"),
    **dict.fromkeys(MIDDLE_ZONES, "Orchestra"),
    **dict.fromkeys(LEFT_ZONES + RIGHT_ZONES, "Tribune"),
    **dict.fromkeys(REAR_ZONES, "Balcony"),
}
ZONE_DIMENSIONS = {
    **dict.fromkeys(FRONT_ZONES + MIDDLE_ZONES, (4, 6)),
    **dict.fromkeys(LEFT_ZONES + RIGHT_ZONES, (5, 6)),
    **dict.fromkeys(REAR_ZONES, (2, 11)),
}
ZONE_CAPACITIES = {
    zone: rows * columns
    for zone, (rows, columns) in ZONE_DIMENSIONS.items()
}

STATUS_LABELS = {
    "AVAILABLE": "Available",
    "HELD": "Held",
    "SOLD": "Sold",
    "BLOCKED": "Unavailable",
}

_ARENA_COMPONENT = components.declare_component(
    "concerthub_svg_arena",
    path=str(Path(__file__).with_name("arena_component")),
)


def is_seat_selectable(status: str) -> bool:
    return status == "AVAILABLE"


def seat_row_label(row_no: int) -> str:
    """Convert a one-based database row number to A..Z, AA.. labels."""
    if row_no < 1:
        raise ValueError("Seat row numbers must be positive.")
    label = ""
    while row_no:
        row_no, remainder = divmod(row_no - 1, 26)
        label = chr(65 + remainder) + label
    return label


def ticket_category(block: str, zone: str | None = None) -> str:
    """Infer a visual ticket category from a section code or stored block name."""
    if zone in ZONE_CATEGORY:
        return ZONE_CATEGORY[zone]
    normalized = block.strip().upper()
    if normalized in ZONE_CATEGORY:
        return ZONE_CATEGORY[normalized]
    tokens = set(re.findall(r"[A-Z]+", normalized))
    if "VIP" in tokens:
        return "VIP"
    if tokens.intersection({"ORCH", "ORCHESTRA"}):
        return "Orchestra"
    if tokens.intersection({"BALC", "BALCONY"}):
        return "Balcony"
    if tokens.intersection({"SIDE", "TRIBUNE", "TRIBUNES"}):
        return "Tribune"
    return "Not encoded in block name"


def _zone_for_block(block: str) -> str | None:
    normalized = block.strip().upper()
    if normalized in ZONE_CATEGORY:
        return normalized

    if normalized == "A":
        return "001"
    if normalized == "B":
        return "004"

    demo_match = re.search(r"DEMO-([A-Z])-(VIP|ORCH|BALC)", normalized)
    if demo_match:
        concert_suffix, category = demo_match.groups()
        category_zones = {
            "VIP": FRONT_ZONES,
            "ORCH": MIDDLE_ZONES,
            "BALC": REAR_ZONES,
        }[category]
        index = ord(concert_suffix) - ord("A")
        if 0 <= index < len(category_zones):
            return category_zones[index]

    if "LEFT" in normalized:
        return LEFT_ZONES[0]
    if "RIGHT" in normalized:
        return RIGHT_ZONES[0]

    category_zones = {
        "VIP": FRONT_ZONES,
        "Orchestra": MIDDLE_ZONES,
        "Tribune": LEFT_ZONES + RIGHT_ZONES,
        "Balcony": REAR_ZONES,
    }
    category = ticket_category(normalized)
    zones = category_zones.get(category)
    return zones[0] if zones else None


def _zone_geometry(zone: str) -> dict[str, Any]:
    rows, columns = ZONE_DIMENSIONS[zone]
    if zone in FRONT_ZONES:
        center_x = (350, 500, 650)[FRONT_ZONES.index(zone)]
        center_y, step_x, step_y, rotation = 152, 12, 12, 0
    elif zone in MIDDLE_ZONES:
        center_x = (350, 500, 650)[MIDDLE_ZONES.index(zone)]
        center_y, step_x, step_y, rotation = 274, 12, 12, 0
    elif zone in LEFT_ZONES:
        center_x, center_y = 172, (330, 415, 500)[LEFT_ZONES.index(zone)]
        step_x, step_y, rotation = 11, 11, -4
    elif zone in RIGHT_ZONES:
        center_x, center_y = 828, (330, 415, 500)[RIGHT_ZONES.index(zone)]
        step_x, step_y, rotation = 11, 11, 4
    else:
        rear_index = REAR_ZONES.index(zone)
        angle = math.radians(140 - rear_index * (100 / (len(REAR_ZONES) - 1)))
        center_x = 500 + 300 * math.cos(angle)
        center_y = 320 + 270 * math.sin(angle)
        tangent_x = -300 * math.sin(angle)
        tangent_y = 270 * math.cos(angle)
        tangent_length = math.hypot(tangent_x, tangent_y)
        tangent = (tangent_x / tangent_length, tangent_y / tangent_length)
        normal = (math.cos(angle), math.sin(angle))
        return {
            "name": zone,
            "category": ZONE_CATEGORY[zone],
            "rows": rows,
            "columns": columns,
            "center_x": center_x,
            "center_y": center_y,
            "rear_tangent": tangent,
            "rear_normal": normal,
        }

    return {
        "name": zone,
        "category": ZONE_CATEGORY[zone],
        "rows": rows,
        "columns": columns,
        "center_x": center_x,
        "center_y": center_y,
        "step_x": step_x,
        "step_y": step_y,
        "rotation": rotation,
    }


def _seat_position(zone_info: dict[str, Any], row_index: int, column_index: int) -> tuple[float, float]:
    rows = zone_info["rows"]
    columns = zone_info["columns"]
    if "rear_tangent" in zone_info:
        along = (column_index - (columns - 1) / 2) * 6
        across = (row_index - (rows - 1) / 2) * 11
        tangent_x, tangent_y = zone_info["rear_tangent"]
        normal_x, normal_y = zone_info["rear_normal"]
        return (
            zone_info["center_x"] + tangent_x * along + normal_x * across,
            zone_info["center_y"] + tangent_y * along + normal_y * across,
        )

    x = zone_info["center_x"] + (
        column_index - (columns - 1) / 2
    ) * zone_info["step_x"]
    y = zone_info["center_y"] + (row_index - (rows - 1) / 2) * zone_info["step_y"]
    rotation = math.radians(zone_info["rotation"])
    dx, dy = x - zone_info["center_x"], y - zone_info["center_y"]
    return (
        zone_info["center_x"] + dx * math.cos(rotation) - dy * math.sin(rotation),
        zone_info["center_y"] + dx * math.sin(rotation) + dy * math.cos(rotation),
    )


def build_arena_seats(
    database_seats: list[dict[str, Any]],
    admin_mode: bool = False,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Create 500 SVG positions and place only real concert inventory in them."""
    zones = {zone: _zone_geometry(zone) for zone in ZONE_ORDER}
    positions: list[dict[str, Any]] = []
    position_by_zone: dict[str, list[dict[str, Any]]] = {}

    for zone in ZONE_ORDER:
        zone_info = zones[zone]
        zone_positions = []
        for row_index in range(zone_info["rows"]):
            for column_index in range(zone_info["columns"]):
                x, y = _seat_position(zone_info, row_index, column_index)
                position = {
                    "seat_id": None,
                    "physical_seat_id": None,
                    "zone": zone,
                    "block": zone,
                    "row_no": row_index + 1,
                    "seat_no": column_index + 1,
                    "category": zone_info["category"],
                    "price": None,
                    "status": "BLOCKED",
                    "is_active": True,
                    "admin_selectable": True,
                    "x": round(x, 2),
                    "y": round(y, 2),
                }
                positions.append(position)
                zone_positions.append(position)
        position_by_zone[zone] = zone_positions

    unplaced: list[dict[str, Any]] = []
    ordered_seats = (
        sorted(
            database_seats,
            key=lambda seat: seat.get("concert_seat_id") is None,
        )
        if admin_mode
        else database_seats
    )
    for seat in ordered_seats:
        block = str(seat["block"])
        normalized_block = block.strip().upper()
        aid_zone = None
        aid_row_index = None
        aid_column_index = None
        if normalized_block == "A" and 1 <= int(seat["row_no"]) <= 5:
            aid_zone = f"B{int(seat['row_no'])}"
            aid_row_index = 0
            aid_column_index = int(seat["seat_no"]) - 1
        elif normalized_block == "B":
            aid_row = int(seat["row_no"])
            aid_seat = int(seat["seat_no"])
            if aid_row in (1, 2):
                aid_zone = "B6"
                aid_row_index = aid_row - 1
                aid_column_index = aid_seat - 1
            elif aid_row == 3:
                aid_zone = "B7"
                aid_row_index = 0
                aid_column_index = aid_seat - 1
            elif aid_row in (4, 5):
                aid_zone = "B8"
                aid_row_index = aid_row - 4
                aid_column_index = aid_seat - 1

        zone = _zone_for_block(block)
        if aid_zone is not None:
            zone = aid_zone
        if zone is None:
            if not admin_mode or seat.get("concert_seat_id") is not None:
                unplaced.append(seat)
            continue
        row_index = int(seat["row_no"]) - 1
        column_index = int(seat["seat_no"]) - 1
        zone_info = zones[zone]
        if aid_row_index is not None and aid_column_index is not None:
            row_index = aid_row_index
            column_index = aid_column_index
        if (
            row_index < 0
            or row_index >= zone_info["rows"]
            or column_index < 0
            or column_index >= zone_info["columns"]
        ):
            if not admin_mode or seat.get("concert_seat_id") is not None:
                unplaced.append(seat)
            continue

        position = position_by_zone[zone][
            row_index * zone_info["columns"] + column_index
        ]
        if (
            position["seat_id"] is not None
            or position["physical_seat_id"] is not None
        ):
            if not admin_mode or seat.get("concert_seat_id") is not None:
                unplaced.append(seat)
            continue

        concert_seat_id = seat.get("concert_seat_id")
        physical_seat_id = seat.get("seat_id")
        seat_status = str(seat.get("seat_status", "BLOCKED"))
        is_active = bool(seat.get("is_active", True))
        position.update(
            seat_id=int(concert_seat_id) if concert_seat_id is not None else None,
            physical_seat_id=(
                int(physical_seat_id) if physical_seat_id is not None else None
            ),
            block=block,
            row_no=int(seat["row_no"]),
            seat_no=int(seat["seat_no"]),
            category=(
                "VIP" if normalized_block == "A"
                else "Standard" if normalized_block == "B"
                else position["category"]
            ),
            price=(
                Decimal(str(seat["price"]))
                if seat.get("price") is not None
                else None
            ),
            status=seat_status,
            is_active=is_active,
            admin_selectable=(
                is_active
                and (
                    concert_seat_id is None
                    or seat_status == "AVAILABLE"
                )
            ),
        )

    return positions, unplaced


def _admin_seat_token(seat: dict[str, Any]) -> str:
    if seat["seat_id"] is not None:
        return f"concert:{seat['seat_id']}"
    if seat["physical_seat_id"] is not None:
        return f"existing:{seat['physical_seat_id']}"
    return f"new:{seat['zone']}:{seat['row_no']}:{seat['seat_no']}"


def _component_seats(
    positions: list[dict[str, Any]],
    admin_mode: bool = False,
) -> list[dict[str, Any]]:
    component_data = []
    for seat in positions:
        component_data.append(
            {
                **seat,
                "price": str(seat["price"]) if seat["price"] is not None else None,
                "admin_token": (
                    _admin_seat_token(seat) if admin_mode else None
                ),
                "row_label": seat_row_label(int(seat["row_no"])),
                "seat_label": (
                    f"{seat_row_label(seat['row_no'])}{seat['seat_no']}"
                ),
            }
        )
    return component_data


def _render_selection_summary(
    selected_seats: list[dict[str, Any]],
    max_tickets: int,
) -> None:
    block_names = sorted({str(seat["block"]) for seat in selected_seats})
    seat_labels = [
        f"{seat['block']} · {seat_row_label(int(seat['row_no']))}{seat['seat_no']}"
        for seat in selected_seats
    ]
    categories = sorted({
        ticket_category(str(seat["block"]))
        for seat in selected_seats
    })
    prices = [Decimal(str(seat["price"])) for seat in selected_seats]
    total = sum(prices, start=Decimal("0.00"))
    price_summary = (
        f"TRY {prices[0]:,.2f}" if prices else "—"
    )
    if len(set(prices)) > 1:
        price_summary = "Mixed"

    st.markdown(
        '<div class="arena-summary-heading">Order summary</div>',
        unsafe_allow_html=True,
    )
    st.caption(f"Maximum {max_tickets} tickets per order")
    summary_rows = (
        ("Selected Blocks", ", ".join(block_names) if block_names else "—"),
        (
            "Selected Seats",
            ", ".join(seat_labels) if seat_labels else "Choose seats in the arena",
        ),
        ("Ticket Category", ", ".join(categories) if categories else "—"),
        ("Unit Price", price_summary),
        ("Number of Tickets", str(len(selected_seats))),
    )
    rows_html = "".join(
        "<div class=\"arena-summary-row\">"
        f"<span>{escape(label)}</span><strong>{escape(value)}</strong>"
        "</div>"
        for label, value in summary_rows
    )
    st.markdown(
        f"""
        <div class="arena-summary">
            {rows_html}
            <div class="arena-summary-total">
                <span>Total Amount</span>
                <strong>TRY {total:,.2f}</strong>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_styles() -> None:
    st.markdown(
        """
        <style>
        .arena-summary-row, .arena-summary-total {
            display: flex;
            justify-content: space-between;
            gap: .6rem;
            padding: .3rem 0;
            border-bottom: 1px solid #f0e2e9;
            font-size: .8rem;
        }
        .arena-summary-heading {
            margin: 0 0 .45rem;
            color: #591d39;
            font-size: 1.05rem;
            font-weight: 750;
        }
        .arena-summary-row span, .arena-summary-total span {
            color: #715363;
            flex: 0 0 40%;
        }
        .arena-summary-row strong {
            color: #352238;
            text-align: right;
            overflow-wrap: anywhere;
        }
        .arena-summary-total {
            display: block;
            border: 0;
            padding-top: .75rem;
        }
        .arena-summary-total span {
            display: block;
            font-weight: 700;
        }
        .arena-summary-total strong {
            display: block;
            margin-top: .2rem;
            color: #591d39;
            font-size: 1.3rem;
        }
        .arena-continue-hint {
            margin: .55rem 0 .35rem;
            color: #806879;
            font-size: .78rem;
            line-height: 1.45;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_arena_seat_picker(
    seats: list[dict[str, Any]],
    concert_id: int,
    max_tickets: int,
) -> list[int]:
    """Render the 500-position map and return selected real MySQL seat IDs."""
    _render_styles()
    if len(seats) > MAX_VENUE_CAPACITY:
        st.error(
            f"This concert has {len(seats)} configured seats, exceeding the "
            f"{MAX_VENUE_CAPACITY}-seat venue limit. Selection is disabled."
        )
        return []

    positions, unplaced = build_arena_seats(seats)
    selection_key = f"arena-selected-seats-{concert_id}"
    selected_ids = {
        int(seat_id) for seat_id in st.session_state.get(selection_key, [])
    }
    available_ids = {
        int(seat["concert_seat_id"])
        for seat in seats
        if is_seat_selectable(str(seat["seat_status"]))
    }
    selected_ids.intersection_update(available_ids)

    if unplaced:
        st.warning(
            f"{len(unplaced)} configured database seat(s) do not fit the "
            "illustrative arena mapping and cannot be selected here."
        )
        placed_ids = {
            int(position["seat_id"])
            for position in positions
            if position["seat_id"] is not None
        }
        available_ids.intersection_update(placed_ids)
        selected_ids.intersection_update(available_ids)

    selected_ids = set(sorted(selected_ids)[:max_tickets])
    st.session_state[selection_key] = sorted(selected_ids)

    map_column, summary_column = st.columns([4, 1.35], gap="medium")
    with map_column:
        st.caption(
            f"500-seat arena · {len(seats)} MySQL seats configured · "
            "Only colored chairs are backed by this concert's database inventory."
        )
        component_result = _ARENA_COMPONENT(
            seats=_component_seats(positions),
            selected_ids=sorted(selected_ids),
            max_tickets=max_tickets,
            view_key=f"concert-{concert_id}",
            default=sorted(selected_ids),
            key=f"arena-svg-{concert_id}",
        )
        if isinstance(component_result, list):
            returned_ids = {
                int(seat_id)
                for seat_id in component_result
                if str(seat_id).isdigit() and int(seat_id) in available_ids
            }
            selected_ids = set(sorted(returned_ids)[:max_tickets])
            st.session_state[selection_key] = sorted(selected_ids)

    selected_seats = [
        seat
        for seat in seats
        if int(seat["concert_seat_id"]) in selected_ids
    ]
    with summary_column:
        with st.container(border=True):
            _render_selection_summary(selected_seats, max_tickets)
            st.markdown(
                '<p class="arena-continue-hint">Continue to enter contact details.</p>',
                unsafe_allow_html=True,
            )
            if st.button(
                "Continue",
                key=f"arena-continue-{concert_id}",
                disabled=not selected_ids,
                type="primary",
            ):
                st.session_state[f"reservation-form-open-{concert_id}"] = True

    return sorted(selected_ids)


def render_admin_seat_map(
    inventory: list[dict[str, Any]],
    concert_id: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Render the admin map and return selected real or configurable positions."""
    assigned = [
        seat for seat in inventory
        if seat.get("concert_seat_id") is not None
    ]
    if len(assigned) > MAX_VENUE_CAPACITY:
        st.error(
            f"This concert has {len(assigned)} configured seats, exceeding the "
            f"{MAX_VENUE_CAPACITY}-seat venue limit. Seat editing is disabled."
        )
        return [], []

    positions, unplaced = build_arena_seats(inventory, admin_mode=True)
    if len(assigned) >= MAX_VENUE_CAPACITY:
        for seat in positions:
            if seat["seat_id"] is None:
                seat["admin_selectable"] = False
    if unplaced:
        st.warning(
            f"{len(unplaced)} configured seat(s) do not fit the interactive arena "
            "and must be reviewed against the database block layout."
        )

    selection_key = f"admin-arena-selected-seat-{concert_id}"
    for seat in positions:
        seat["admin_token"] = _admin_seat_token(seat)
    valid_tokens = {
        seat["admin_token"]
        for seat in positions
        if seat["admin_selectable"]
    }
    stored_tokens = st.session_state.get(selection_key, [])
    if isinstance(stored_tokens, str):
        stored_tokens = [stored_tokens] if stored_tokens else []
    selected_tokens = [
        str(token) for token in stored_tokens
        if str(token) in valid_tokens
    ]

    st.caption(
        f"500-seat arena · {len(assigned)} seats configured for this concert · "
        "Click a block label to select all configurable seats in that block, or click "
        "individual chairs. Apply one price to the current selection."
    )
    component_result = _ARENA_COMPONENT(
        seats=_component_seats(positions, admin_mode=True),
        selected_ids=selected_tokens,
        max_tickets=MAX_VENUE_CAPACITY,
        mode="admin",
        view_key=f"admin-concert-{concert_id}",
        default=selected_tokens,
        key=f"admin-arena-svg-{concert_id}",
    )
    if isinstance(component_result, list):
        selected_tokens = [
            str(token)
            for token in component_result
            if str(token) in valid_tokens
        ]
    st.session_state[selection_key] = selected_tokens

    selected_positions = [
        seat for seat in positions
        if seat["admin_token"] in selected_tokens
    ]
    return selected_positions, positions
