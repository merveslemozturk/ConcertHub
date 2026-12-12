import os
import sys
import unittest
from unittest.mock import patch

from scripts.seed_demo_staff import _validate_target_environment, main
from scripts.seed_lab3_demo import _validate_target_environment as validate_lab3_seed


class DemoStaffSeedGuardTests(unittest.TestCase):
    def test_seed_requires_explicit_command_line_opt_in(self):
        with patch.object(sys, "argv", ["seed_demo_staff.py"]):
            with self.assertRaises(SystemExit) as error:
                main()
        self.assertEqual(error.exception.code, 2)

    def test_seed_rejects_non_loopback_or_unapproved_database(self):
        unsafe_values = {
            "MYSQL_HOST": "db.example.test",
            "MYSQL_PORT": "3307",
            "MYSQL_DATABASE": "concerthub_lab3_test",
        }
        with patch.dict(os.environ, unsafe_values, clear=False):
            with self.assertRaisesRegex(RuntimeError, "loopback"):
                _validate_target_environment()

    def test_seed_allows_only_the_isolated_test_target(self):
        safe_values = {
            "MYSQL_HOST": "127.0.0.1",
            "MYSQL_PORT": "3307",
            "MYSQL_DATABASE": "concerthub_lab3_test",
        }
        with patch.dict(os.environ, safe_values, clear=False):
            _validate_target_environment()

    def test_lab3_demo_seed_has_the_same_database_guard(self):
        safe_values = {
            "MYSQL_HOST": "127.0.0.1",
            "MYSQL_PORT": "3307",
            "MYSQL_DATABASE": "concerthub_lab3_test",
        }
        with patch.dict(os.environ, safe_values, clear=False):
            validate_lab3_seed()


if __name__ == "__main__":
    unittest.main()
