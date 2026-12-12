"""Premium customer home page built from live concert inventory."""

import base64
from datetime import datetime
from functools import lru_cache
from html import escape
from pathlib import Path
from typing import Any

import streamlit as st

from app.services.artwork import uploaded_concert_image

ASSET_DIRECTORY = Path(__file__).resolve().parents[1] / "assets"
IMAGE_DIRECTORY = ASSET_DIRECTORY / "images"
CARD_IMAGES = (
    IMAGE_DIRECTORY / "concert-stage-1.jpg",
    IMAGE_DIRECTORY / "concert-stage-2.jpg",
)
FALLBACK_IMAGE = IMAGE_DIRECTORY / "concert-fallback.svg"


def concert_image_path(concert_id: int, concert_index: int = 0) -> Path:
    uploaded_image = uploaded_concert_image(concert_id)
    if uploaded_image is not None:
        return uploaded_image
    image_path = CARD_IMAGES[concert_index % len(CARD_IMAGES)]
    return image_path if image_path.is_file() else FALLBACK_IMAGE


@lru_cache(maxsize=8)
def _image_data_uri(image_path: str) -> str:
    path = Path(image_path)
    if not path.is_file():
        path = FALLBACK_IMAGE
    mime_type = "image/svg+xml" if path.suffix.lower() == ".svg" else "image/jpeg"
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"


def _format_event_date(value: datetime) -> str:
    return value.strftime("%a, %d %b %Y · %H:%M")


def render_home(concerts: list[dict[str, Any]]) -> int | None:
    hero_uri = _image_data_uri(str(IMAGE_DIRECTORY / "hero-crowd.jpg"))
    st.markdown(
        f"""
        <section class="home-hero" style="background-image:url('{hero_uri}')">
          <div class="home-hero-content">
            <p class="home-eyebrow">The night is yours</p>
            <h1>Discover Your Next Live Experience</h1>
            <p class="home-hero-copy">
              Find your people, feel the music, and make a night worth remembering.
            </p>
            <a class="hero-cta" href="#upcoming-concerts">Explore Concerts&nbsp; ↗</a>
          </div>
        </section>
        """,
        unsafe_allow_html=True,
    )
    st.markdown(
        """
        <div class="home-section-heading" id="upcoming-concerts">
          <div>
            <h2>Upcoming Concerts</h2>
            <p>Choose your next unforgettable night out.</p>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not concerts:
        st.info("There are no upcoming concerts available right now.")
        return None

    selected_concert_id: int | None = None
    columns = st.columns(3, gap="large")
    for index, concert in enumerate(concerts):
        concert_id = int(concert["concert_id"])
        image_path = concert_image_path(concert_id, index)
        with columns[index % len(columns)]:
            with st.container(key=f"concert-card-{concert_id}"):
                st.image(
                    str(image_path),
                    width="stretch",
                    caption=None,
                )
                title = escape(str(concert["title"]))
                description = escape(
                    (concert["description"] or "A live concert experience.")
                    .strip()
                )
                status = str(concert["status"])
                event_date = escape(
                    _format_event_date(concert["event_datetime"])
                )
                starting_price = concert.get("starting_price")
                available_seats = int(concert.get("available_seats") or 0)
                if starting_price is None or available_seats == 0:
                    price_label = "No seats available"
                else:
                    price_label = f"TRY {starting_price:,.2f}"
                st.markdown(
                    f"""
                    <div class="concert-card-body">
                      <p class="concert-card-kicker">Live event · {escape(status.replace("_", " ").title())}</p>
                      <h3 class="concert-card-title">{title}</h3>
                      <p class="concert-card-description">{description}</p>
                      <div class="concert-card-meta">
                        <span><b>Date</b> {event_date}</span>
                      </div>
                      <div class="concert-price-row">
                        <div>
                          <span class="concert-price-label">Starting from · {available_seats} seats available</span>
                          <span class="concert-price">{escape(price_label)}</span>
                        </div>
                        <span class="concert-status">{escape(status.replace("_", " ").title())}</span>
                      </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                can_buy = status == "ON_SALE" and available_seats > 0
                if st.button(
                    "Buy Ticket",
                    key=f"buy-ticket-{concert_id}",
                    type="primary",
                    disabled=not can_buy,
                    width="stretch",
                ):
                    selected_concert_id = concert_id

    st.markdown(
        """
        <p class="home-note">
          Concert imagery is illustrative. Event details, starting prices, and
          available seat counts are read from live MySQL records.
        </p>
        """,
        unsafe_allow_html=True,
    )
    return selected_concert_id
