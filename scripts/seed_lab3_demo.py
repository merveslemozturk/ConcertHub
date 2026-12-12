"""Safely rebuild and seed the isolated 100-seat Lab 3 test database."""

import argparse
import os
import subprocess
import sys
from pathlib import Path

import bcrypt
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

load_dotenv(PROJECT_ROOT / ".env")
from app.database import connection_scope, transaction

TARGET_DATABASE = "concerthub_lab3_test"
TARGET_PORT = 3307
DDL_FILE = PROJECT_ROOT / "sql" / "01_schema_ddl_test.sql"
SEED_FILE = PROJECT_ROOT / "sql" / "02_data_seed_aid100.sql"


def _validate_target_environment() -> None:
    host = os.getenv("MYSQL_HOST", "").strip().lower()
    port = os.getenv("MYSQL_PORT", "3306").strip()
    database = os.getenv("MYSQL_DATABASE", "").strip()
    if host not in {"127.0.0.1", "localhost", "::1"}:
        raise RuntimeError("Lab 3 seeding is restricted to a loopback MySQL host.")
    if port != str(TARGET_PORT) or database != TARGET_DATABASE:
        raise RuntimeError(
            "Lab 3 seeding is restricted to "
            f"127.0.0.1:{TARGET_PORT}/{TARGET_DATABASE}."
        )


def _run_mysql_file(sql_file: Path) -> None:
    password = os.getenv("MYSQL_PASSWORD", "")
    command = [
        "mysql",
        f"--host={os.getenv('MYSQL_HOST', '127.0.0.1')}",
        f"--port={os.getenv('MYSQL_PORT', '3306')}",
        f"--user={os.getenv('MYSQL_USER', '')}",
        "--protocol=TCP",
    ]
    environment = os.environ.copy()
    environment["MYSQL_PWD"] = password
    with sql_file.open("rb") as sql_input:
        result = subprocess.run(
            command,
            stdin=sql_input,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=environment,
            check=False,
        )
    if result.returncode != 0:
        error = result.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"MySQL rejected {sql_file.name}: {error}")


def _set_supplied_seed_staff_passwords() -> None:
    accounts = (
        ("admin@example.test", "DemoAdmin2026!", "ADMIN"),
        ("gate@example.test", "DemoGate2026!", "GATE_STAFF"),
        ("finance@example.test", "DemoFinance2026!", "FINANCE"),
        ("gate2@example.test", "DemoGate22026!", "GATE_STAFF"),
    )
    with connection_scope() as connection:
        with transaction(connection):
            cursor = connection.cursor()
            try:
                for email, password, _role in accounts:
                    password_hash = bcrypt.hashpw(
                        password.encode("utf-8"), bcrypt.gensalt()
                    ).decode("ascii")
                    cursor.execute(
                        "UPDATE Users SET password_hash=%s "
                        "WHERE email=%s",
                        (password_hash, email),
                    )
            finally:
                cursor.close()


def seed_lab3_demo(migrate: bool = False) -> dict[str, int]:
    """Optionally rebuild the isolated DDL, then apply the supplied 100-seat AID seed."""
    _validate_target_environment()
    if migrate:
        _run_mysql_file(DDL_FILE)
    _run_mysql_file(SEED_FILE)
    _set_supplied_seed_staff_passwords()

    with connection_scope() as connection:
        cursor = connection.cursor(dictionary=True)
        try:
            counts = {}
            for table in (
                "Users", "Concerts", "Seats", "ConcertSeats",
                "Orders", "Payments", "Refunds", "Tickets",
                "TicketDeliveries", "ScanLogs",
            ):
                cursor.execute(f"SELECT COUNT(*) AS count FROM {table}")
                counts[table.lower()] = int(cursor.fetchone()["count"])
            return counts
        finally:
            cursor.close()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Safely rebuild and seed the isolated 100-seat Lab 3 test database."
    )
    parser.add_argument(
        "--confirm-isolated-test-db",
        action="store_true",
        help="Explicitly confirm 127.0.0.1:3307/concerthub_lab3_test.",
    )
    parser.add_argument(
        "--migrate-and-seed",
        action="store_true",
        help="Drop only the isolated test database and rebuild the authoritative DDL.",
    )
    args = parser.parse_args()
    if not args.confirm_isolated_test_db:
        parser.error("Pass --confirm-isolated-test-db to explicitly enable this seed.")
    counts = seed_lab3_demo(migrate=args.migrate_and_seed)
    print(
        "AID 100-seat seed completed: "
        f"{counts['users']} users, {counts['concerts']} concerts, "
        f"{counts['seats']} physical seats."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
