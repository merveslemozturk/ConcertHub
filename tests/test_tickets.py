import re
import unittest
from datetime import datetime
from io import BytesIO

from app.services.tickets import (
    build_ticket_pdf,
    create_qr_image,
    decode_qr_image,
)


class DigitalTicketTests(unittest.TestCase):
    def test_generated_ticket_qr_round_trips_through_decoder(self):
        token = "a" * 64
        image_buffer = BytesIO()
        create_qr_image(token).save(image_buffer, format="PNG")

        self.assertEqual(decode_qr_image(image_buffer.getvalue()), token)

    def test_decoder_rejects_non_image_upload(self):
        with self.assertRaisesRegex(ValueError, "not a readable image"):
            decode_qr_image(b"not an image")

    def test_pdf_contains_one_page_per_active_ticket(self):
        order = {
            "order_id": "12345678-1234-1234-1234-123456789012",
            "concert_title": "Test Concert",
            "event_datetime": datetime(2030, 6, 1, 20, 0),
            "customer_name": "Test Customer",
            "tickets": [
                {
                    "row_label": "A",
                    "block": "001",
                    "seat_no": seat_no,
                    "category": "VIP",
                    "price_paid": 125.00,
                    "serial_no": f"CH-2030-{seat_no:06d}",
                    "qr_token": f"{seat_no:064d}",
                }
                for seat_no in (1, 2)
            ],
        }

        pdf = build_ticket_pdf(order)

        self.assertTrue(pdf.startswith(b"%PDF-"))
        self.assertEqual(len(re.findall(rb"/Type\s*/Page\b", pdf)), 2)

    def test_pdf_rejects_orders_without_active_tickets(self):
        with self.assertRaisesRegex(ValueError, "no active tickets"):
            build_ticket_pdf({"tickets": []})


if __name__ == "__main__":
    unittest.main()
