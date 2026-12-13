"""QR generation, image decoding, and downloadable ticket PDFs."""

from html import escape
from io import BytesIO
from pathlib import Path
from typing import Any

import qrcode
import zxingcpp
from PIL import Image, UnidentifiedImageError
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A5
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle

MAX_QR_IMAGE_BYTES = 10 * 1024 * 1024
MAX_QR_IMAGE_PIXELS = 20_000_000
TICKET_ENTRY_NOTICE = (
    "Please download this PDF or take a screenshot and keep your ticket safe. "
    "Lost tickets cannot be used for entry. At the gate, you may present either "
    "the QR code or the ticket number printed on your ticket for validation."
)


def create_qr_image(token: str) -> Image.Image:
    """Render a high-contrast QR image for one stored ticket token."""
    if not token:
        raise ValueError("A QR token is required to create a ticket code.")
    code = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=4,
    )
    code.add_data(token)
    code.make(fit=True)
    return code.make_image(fill_color="#312e81", back_color="white").get_image().convert("RGB")


def decode_qr_image(image_data: bytes) -> str:
    """Decode exactly one QR code from a camera capture or uploaded image."""
    if not image_data:
        raise ValueError("Capture or upload a QR image first.")
    if len(image_data) > MAX_QR_IMAGE_BYTES:
        raise ValueError("QR images must be 10 MB or smaller.")

    try:
        with Image.open(BytesIO(image_data)) as image:
            if image.width * image.height > MAX_QR_IMAGE_PIXELS:
                raise ValueError("QR image dimensions are too large to process.")
            image.load()
            normalized_image = image.convert("RGB")
    except (
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        UnidentifiedImageError,
        OSError,
    ) as error:
        raise ValueError("The uploaded file is not a readable image.") from error

    barcodes = zxingcpp.read_barcodes(
        normalized_image,
        formats=zxingcpp.BarcodeFormat.QRCode,
    )
    if len(barcodes) != 1:
        raise ValueError("The image must contain exactly one readable QR code.")
    token = barcodes[0].text.strip()
    if not token:
        raise ValueError("The QR code does not contain a ticket token.")
    return token


def build_ticket_pdf(order: dict[str, Any]) -> bytes:
    """Create one printable PDF page for every active ticket in an order."""
    tickets = order.get("tickets")
    if not tickets:
        raise ValueError("There are no active tickets to include in a PDF.")

    buffer = BytesIO()
    page_width, page_height = A5
    pdf = Canvas(buffer, pagesize=A5, pageCompression=1)
    regular_font, bold_font = _font_names()

    for ticket in tickets:
        _draw_ticket_page(
            pdf,
            ticket,
            order,
            page_width,
            page_height,
            regular_font,
            bold_font,
        )
        pdf.showPage()

    pdf.save()
    return buffer.getvalue()


def _font_names() -> tuple[str, str]:
    regular_path = Path("/System/Library/Fonts/Supplemental/Arial.ttf")
    bold_path = Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf")
    if regular_path.is_file() and bold_path.is_file():
        if "ConcertHubArial" not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont("ConcertHubArial", str(regular_path)))
        if "ConcertHubArial-Bold" not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont("ConcertHubArial-Bold", str(bold_path)))
        return "ConcertHubArial", "ConcertHubArial-Bold"
    return "Helvetica", "Helvetica-Bold"


def _draw_paragraph(
    pdf: Canvas,
    text: str,
    x: float,
    top: float,
    width: float,
    font_name: str,
    font_size: float,
    color: Any,
) -> float:
    style = ParagraphStyle(
        name="ConcertHubTicket",
        fontName=font_name,
        fontSize=font_size,
        leading=font_size * 1.25,
        textColor=color,
        spaceAfter=0,
    )
    paragraph = Paragraph(escape(str(text)), style)
    _, height = paragraph.wrap(width, 140)
    paragraph.drawOn(pdf, x, top - height)
    return top - height


def _draw_ticket_page(
    pdf: Canvas,
    ticket: dict[str, Any],
    order: dict[str, Any],
    page_width: float,
    page_height: float,
    regular_font: str,
    bold_font: str,
) -> None:
    purple = HexColor("#312e81")
    accent = HexColor("#7c3aed")
    pale = HexColor("#f5f3ff")
    margin = 28

    pdf.setFillColor(purple)
    pdf.rect(0, page_height - 160, page_width, 160, fill=1, stroke=0)
    pdf.setFillColor(accent)
    pdf.roundRect(margin, page_height - 52, page_width - 2 * margin, 30, 8, fill=1, stroke=0)
    pdf.setFillColor(white)
    pdf.setFont(bold_font, 18)
    pdf.drawString(margin + 12, page_height - 42, "ConcertHub")
    pdf.setFont(regular_font, 8)
    pdf.drawRightString(page_width - margin - 10, page_height - 41, "DIGITAL CONCERT TICKET")

    title_bottom = _draw_paragraph(
        pdf,
        str(order["concert_title"]),
        margin,
        page_height - 72,
        page_width - 2 * margin,
        bold_font,
        15,
        white,
    )
    _draw_paragraph(
        pdf,
        order["event_datetime"].strftime("%A, %d %B %Y · %H:%M"),
        margin,
        title_bottom - 9,
        page_width - 2 * margin,
        regular_font,
        10,
        HexColor("#ede9fe"),
    )

    pdf.setFillColor(pale)
    pdf.roundRect(margin, 91, page_width - 2 * margin, page_height - 270, 12, fill=1, stroke=0)
    details_x = margin + 16
    details_top = page_height - 196
    details_width = 184

    fields = (
        ("CUSTOMER", order["customer_name"]),
        ("ORDER ID", order["order_id"]),
        ("SECTION / BLOCK", ticket["block"]),
        ("ROW / SEAT", f"{ticket['row_label']} / {ticket['seat_no']}"),
        ("CATEGORY", ticket["category"]),
        ("PRICE PAID", f"TRY {ticket['price_paid']:,.2f}"),
    )
    for label, value in fields:
        value_font_size = 8 if label == "ORDER ID" else 10
        pdf.setFillColor(HexColor("#64748b"))
        pdf.setFont(bold_font, 7)
        pdf.drawString(details_x, details_top, label)
        details_top -= 11
        details_top = _draw_paragraph(
            pdf,
            str(value),
            details_x,
            details_top,
            details_width,
            bold_font,
            value_font_size,
            purple,
        ) - 10

    qr_image = create_qr_image(str(ticket["qr_token"]))
    qr_buffer = BytesIO()
    qr_image.save(qr_buffer, format="PNG")
    qr_buffer.seek(0)
    qr_size = 126
    qr_x = page_width - margin - 16 - qr_size
    pdf.drawImage(
        ImageReader(qr_buffer),
        qr_x,
        225,
        width=qr_size,
        height=qr_size,
        preserveAspectRatio=True,
        mask="auto",
    )
    pdf.setFillColor(HexColor("#475569"))
    pdf.setFont(regular_font, 8)
    pdf.drawCentredString(qr_x + qr_size / 2, 213, "Present this QR code at the gate")
    pdf.setFillColor(purple)
    pdf.setFont(bold_font, 9)
    pdf.drawCentredString(page_width / 2, 75, str(ticket["serial_no"]))
    pdf.setFillColor(HexColor("#fff1f2"))
    pdf.roundRect(margin, 8, page_width - 2 * margin, 47, 7, fill=1, stroke=0)
    _draw_paragraph(
        pdf,
        TICKET_ENTRY_NOTICE,
        margin + 8,
        47,
        page_width - 2 * margin - 16,
        regular_font,
        7,
        HexColor("#591D39"),
    )
