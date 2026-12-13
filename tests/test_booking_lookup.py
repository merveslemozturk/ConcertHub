import unittest
from unittest.mock import patch

from app.services import booking


class GuestOrderLookupTests(unittest.TestCase):
    @patch("app.services.booking.fetch_all", return_value=[{"order_id": "order-1"}])
    def test_phone_lookup_normalizes_spaces_and_returns_order_ids(self, fetch_all):
        order_ids = booking.guest_orders_by_phone(
            "guest@example.test", "+90 555 123 4567"
        )

        self.assertEqual(order_ids, ["order-1"])
        query, parameters = fetch_all.call_args.args
        self.assertIn("customer_email = %s", query)
        self.assertIn("REPLACE(customer_phone, ' ', '') = %s", query)
        self.assertIn("ORDER BY created_at DESC", query)
        self.assertEqual(parameters, ("guest@example.test", "+905551234567"))

    @patch(
        "app.services.booking.fetch_one",
        return_value={"order_id": "order-1"},
    )
    def test_ticket_lookup_uses_email_and_serial_parameters(self, fetch_one):
        order_id = booking.guest_order_by_ticket(
            " guest@example.test ", " CH-2030-000001 "
        )

        self.assertEqual(order_id, "order-1")
        query, parameters = fetch_one.call_args.args
        self.assertIn("JOIN Orders AS orders", query)
        self.assertIn("orders.customer_email = %s", query)
        self.assertIn("ticket.serial_no = %s", query)
        self.assertEqual(parameters, ("guest@example.test", "CH-2030-000001"))

    @patch(
        "app.services.booking.fetch_all",
        return_value=[{"channel": "EMAIL"}, {"channel": "SMS"}],
    )
    def test_delivery_channels_are_queried_for_the_order(self, fetch_all):
        channels = booking.delivery_channels("order-1")

        self.assertEqual(channels, ["EMAIL", "SMS"])
        query, parameters = fetch_all.call_args.args
        self.assertIn("SELECT DISTINCT channel FROM TicketDeliveries", query)
        self.assertIn("WHERE order_id = %s", query)
        self.assertEqual(parameters, ("order-1",))


if __name__ == "__main__":
    unittest.main()
