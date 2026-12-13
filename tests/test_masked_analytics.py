import unittest
from unittest.mock import patch

from app.services.analytics import masked_deliveries, masked_orders
from app.services.auth import Actor, AuthorizationError


class MaskedAnalyticsTests(unittest.TestCase):
    def setUp(self):
        self.finance = Actor(user_id=1, full_name="Finance", role="FINANCE")
        self.gate_staff = Actor(user_id=2, full_name="Gate Staff", role="GATE_STAFF")

    @patch("app.services.analytics.fetch_all", return_value=[])
    def test_finance_can_read_masked_orders(self, fetch_all):
        masked_orders(self.finance)

        query, parameters = fetch_all.call_args.args
        self.assertIn("FROM v_orders_masked", query)
        self.assertIn("customer_name_masked", query)
        self.assertIn("customer_email_masked", query)
        self.assertIn("customer_phone_masked", query)
        self.assertIn("LIMIT %s", query)
        self.assertEqual(parameters, (200,))

    @patch("app.services.analytics.fetch_all", return_value=[])
    def test_finance_can_read_masked_deliveries(self, fetch_all):
        masked_deliveries(self.finance)

        query, parameters = fetch_all.call_args.args
        self.assertIn("FROM v_ticket_deliveries_masked", query)
        self.assertIn("destination_masked", query)
        self.assertIn("LIMIT %s", query)
        self.assertEqual(parameters, (200,))

    @patch("app.services.analytics.fetch_all")
    def test_gate_staff_cannot_read_either_masked_report(self, fetch_all):
        for report in (masked_orders, masked_deliveries):
            with self.subTest(report=report.__name__):
                with self.assertRaises(AuthorizationError):
                    report(self.gate_staff)

        fetch_all.assert_not_called()


if __name__ == "__main__":
    unittest.main()
