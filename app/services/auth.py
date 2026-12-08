"""Staff authentication and application-layer role checks."""

from dataclasses import dataclass
from typing import Any

import bcrypt

from app.database import connection_scope, transaction

STAFF_ROLES = ("ADMIN", "FINANCE", "GATE_STAFF")


@dataclass(frozen=True)
class Actor:
    user_id: int
    full_name: str
    role: str


class AuthorizationError(PermissionError):
    pass


def require_role(actor: Actor | None, *allowed_roles: str) -> Actor:
    if actor is None or actor.role not in allowed_roles:
        raise AuthorizationError("Your staff role is not permitted to perform this action.")
    return actor


def authenticate(email: str, password: str) -> Actor | None:
    with connection_scope() as connection:
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT user_id, full_name, password_hash, role, is_active "
                "FROM Users WHERE email = %s",
                (email.strip(),),
            )
            user = cursor.fetchone()
        finally:
            cursor.close()
    if not user or not user["is_active"] or user["role"] not in STAFF_ROLES:
        return None
    try:
        valid = bcrypt.checkpw(password.encode("utf-8"), user["password_hash"].encode("utf-8"))
    except ValueError:
        return None
    if not valid:
        return None
    return Actor(user["user_id"], user["full_name"], user["role"])


def create_staff(actor: Actor, full_name: str, email: str, password: str, role: str) -> None:
    require_role(actor, "ADMIN")
    if role not in STAFF_ROLES:
        raise ValueError("Select ADMIN, FINANCE, or GATE_STAFF.")
    if len(password) < 12:
        raise ValueError("Staff passwords must contain at least 12 characters.")
    if len(password.encode("utf-8")) > 72:
        raise ValueError("Staff passwords cannot exceed 72 UTF-8 bytes.")
    password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    with connection_scope() as connection:
        with transaction(connection):
            cursor = connection.cursor()
            try:
                cursor.execute(
                    "INSERT INTO Users (full_name, email, password_hash, role) "
                    "VALUES (%s, %s, %s, %s)",
                    (full_name.strip(), email.strip(), password_hash, role),
                )
            finally:
                cursor.close()


def deactivate_staff(actor: Actor, user_id: int) -> None:
    require_role(actor, "ADMIN")
    if actor.user_id == user_id:
        raise ValueError("You cannot deactivate your own signed-in account.")
    with connection_scope() as connection:
        with transaction(connection):
            cursor = connection.cursor()
            try:
                cursor.execute(
                    "UPDATE Users SET is_active = FALSE WHERE user_id = %s",
                    (user_id,),
                )
                if cursor.rowcount != 1:
                    raise ValueError("The selected staff account does not exist.")
            finally:
                cursor.close()


def list_staff(actor: Actor) -> list[dict[str, Any]]:
    require_role(actor, "ADMIN")
    with connection_scope() as connection:
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT user_id, full_name, email, role, is_active, created_at "
                "FROM Users ORDER BY user_id"
            )
            return cursor.fetchall()
        finally:
            cursor.close()
