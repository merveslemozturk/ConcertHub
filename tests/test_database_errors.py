import unittest

from app.database import friendly_database_error
from app.services.auth import Actor, AuthorizationError, require_role


class FakeDatabaseError(Exception):
    def __init__(self, errno: int, msg: str):
        super().__init__(msg)
        self.errno = errno
        self.msg = msg


class FriendlyDatabaseErrorTests(unittest.TestCase):
    def test_known_mysql_errors_have_safe_messages(self):
        cases = {
            1062: "already exists",
            1216: "does not exist",
            1217: "still referenced",
            1451: "still referenced",
            1452: "does not exist",
            3819: "validation rule",
            1644: "business rule",
        }
        for code, expected in cases.items():
            with self.subTest(code=code):
                message = friendly_database_error(FakeDatabaseError(code, "database detail"))
                self.assertIn(expected, message)
                self.assertNotIn("database detail", message)

    def test_trigger_message_preserves_rule_identifier(self):
        message = friendly_database_error(
            FakeDatabaseError(1644, "BR-08: no refund within 48 hours")
        )
        self.assertIn("BR-08", message)
        self.assertIn("no refund within 48 hours", message)


class AuthorizationTests(unittest.TestCase):
    def test_role_guard_rejects_an_unauthorized_actor(self):
        gate_staff = Actor(user_id=8, full_name="Gate User", role="GATE_STAFF")
        with self.assertRaises(AuthorizationError):
            require_role(gate_staff, "ADMIN")

    def test_role_guard_rejects_missing_actor(self):
        with self.assertRaises(AuthorizationError):
            require_role(None, "FINANCE")


if __name__ == "__main__":
    unittest.main()
