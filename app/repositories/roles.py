import sqlite3
from datetime import datetime, timezone


def aktualni_role(db: sqlite3.Connection, user_id: int) -> list[str]:
    """Vrátí seznam kódů rolí, které uživateli právě teď platí."""
    nyni = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    radky = db.execute(
        """
        SELECT r.code
        FROM user_roles ur
        JOIN roles r ON r.id = ur.role_id
        WHERE ur.user_id = ?
          AND ur.valid_from <= ?
          AND (ur.valid_to IS NULL OR ur.valid_to > ?)
        """,
        (user_id, nyni, nyni),
    ).fetchall()
    return [r["code"] for r in radky]


def prirad_roli(db: sqlite3.Connection, user_id: int, role_code: str) -> None:
    """Přiřadí uživateli roli od aktuálního okamžiku."""
    role = db.execute("SELECT id FROM roles WHERE code = ?", (role_code,)).fetchone()
    if role:
        nyni = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        db.execute(
            "INSERT INTO user_roles (user_id, role_id, valid_from) VALUES (?, ?, ?)",
            (user_id, role["id"], nyni),
        )
