"""Create missing staff demo accounts in the isolated local MySQL test database."""

import argparse
import os
import secrets
import sys
from pathlib import Path

PROJECT_ROOT = str(Path(__file__).resolve().parents[1])
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import bcrypt
from mysql.connector import Error as MySQLError

from app.database import connection_scope, transaction

TARGET_DATABASE = "concerthub_test_squad18"
TARGET_PORT = 3307
DEMO_ACCOUNTS = (
    ("ConcertHub Demo Admin", "demo-admin@example.test", "ADMIN"),
    ("ConcertHub Demo Finance", "demo-finance@example.test", "FINANCE"),
    ("ConcertHub Demo Gate Staff", "demo-gate@example.test", "GATE_STAFF"),
)


def _validate_target_environment() -> None:
    host = os.getenv("MYSQL_HOST", "").strip().lower()
    port = os.getenv("MYSQL_PORT", "3306").strip()
    database = os.getenv("MYSQL_DATABASE", "").strip()
    if host not in {"127.0.0.1", "localhost", "::1"}:
        raise RuntimeError("Demo staff seeding is restricted to a loopback MySQL host.")
    if port != str(TARGET_PORT) or database != TARGET_DATABASE:
        raise RuntimeError(
            "Demo staff seeding is restricted to "
            f"127.0.0.1:{TARGET_PORT}/{TARGET_DATABASE}."
        )


def seed_demo_staff() -> list[tuple[str, str, str]]:
    _validate_target_environment()
    created: list[tuple[str, str, str]] = []
    with connection_scope() as connection:
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT VERSION() AS version, @@port AS port, "
                "DATABASE() AS database_name"
            )
            server = cursor.fetchone()
        finally:
            cursor.close()
        if (
            not str(server["version"]).startswith("8.0.")
            or server["port"] != TARGET_PORT
            or server["database_name"] != TARGET_DATABASE
        ):
            raise RuntimeError(
                "Connected server is not the approved isolated MySQL 8 test database."
            )

        with transaction(connection):
            cursor = connection.cursor(dictionary=True)
            try:
                for full_name, email, role in DEMO_ACCOUNTS:
                    cursor.execute(
                        "SELECT user_id FROM Users WHERE email = %s",
                        (email,),
                    )
                    if cursor.fetchone():
                        continue

                    password = secrets.token_urlsafe(24)
                    password_hash = bcrypt.hashpw(
                        password.encode("utf-8"), bcrypt.gensalt()
                    ).decode("ascii")
                    cursor.execute(
                        "INSERT INTO Users (full_name, email, password_hash, role) "
                        "VALUES (%s, %s, %s, %s)",
                        (full_name, email, password_hash, role),
                    )
                    created.append((email, role, password))
            finally:
                cursor.close()
    return created


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Insert missing demo staff accounts in the isolated test database."
    )
    parser.add_argument(
        "--confirm-isolated-test-db",
        action="store_true",
        help="Explicitly confirm the hard-coded localhost:3307 test target.",
    )
    args = parser.parse_args()
    if not args.confirm_isolated_test_db:
        parser.error("Pass --confirm-isolated-test-db to explicitly enable this seed.")
    try:
        created = seed_demo_staff()
    except (RuntimeError, MySQLError) as error:
        parser.exit(1, f"Demo staff seed failed: {error}\n")

    if not created:
        print("No accounts were created. Existing matching users were left unchanged.")
        return 0
    print("New one-time demo credentials (shown only for accounts created now):")
    for email, role, password in created:
        print(f"{role}: {email} | Password: {password}")
    print("Save these credentials securely; the script never prints stored passwords.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
