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
        db.commit()


def pridej_roli_v_case(db: sqlite3.Connection, user_id: int, role_code: str) -> tuple[bool, str]:
    """Přidá uživateli zadanou roli od aktuálního okamžiku, pokud ji ještě nemá aktivní."""
    role = db.execute("SELECT id FROM roles WHERE code = ?", (role_code,)).fetchone()
    uzivatel = db.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone()
    if not role or not uzivatel:
        return False, "Uživatel nebo role nebyla nalezena."

    aktivni = aktualni_role(db, user_id)
    if role_code in aktivni:
        return False, "Uživatel už tuto roli aktuálně má."

    nyni = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    db.execute(
        "INSERT INTO user_roles (user_id, role_id, valid_from) VALUES (?, ?, ?)",
        (user_id, role["id"], nyni),
    )
    db.commit()
    return True, "Role byla přidána."


def zmen_roli_v_case(db: sqlite3.Connection, user_id: int, nova_role_code: str) -> bool:
    """
    Ukončí dosavadní aktivní záznamy rolí uživatele nastavením valid_to = teď
    a vloží nový řádek s novou rolí platnou od teď (zachová historii).
    """
    role = db.execute("SELECT id FROM roles WHERE code = ?", (nova_role_code,)).fetchone()
    uzivatel = db.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone()
    if not role or not uzivatel:
        return False

    nyni = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    db.execute(
        """
        UPDATE user_roles
        SET valid_to = ?
        WHERE user_id = ?
          AND valid_from <= ?
          AND (valid_to IS NULL OR valid_to > ?)
        """,
        (nyni, user_id, nyni, nyni),
    )
    db.execute(
        "INSERT INTO user_roles (user_id, role_id, valid_from) VALUES (?, ?, ?)",
        (user_id, role["id"], nyni),
    )
    db.commit()
    return True


def odeber_roli_v_case(db: sqlite3.Connection, user_id: int, role_code: str) -> tuple[bool, str]:
    """
    Ukončí platnost zadané role uživatele od aktuálního okamžiku,
    pokud mu i po odebrání zůstane alespoň jedna aktivní role.
    """
    role = db.execute("SELECT id FROM roles WHERE code = ?", (role_code,)).fetchone()
    uzivatel = db.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone()
    if not role or not uzivatel:
        return False, "Uživatel nebo role nebyla nalezena."

    aktivni = aktualni_role(db, user_id)
    if role_code not in aktivni:
        return False, "Uživatel tuto roli aktuálně nemá."

    if len(aktivni) <= 1:
        return False, "Uživatel musí mít alespoň jednu roli – poslední roli nelze odebrat."

    nyni = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    db.execute(
        """
        UPDATE user_roles
        SET valid_to = ?
        WHERE user_id = ?
          AND role_id = ?
          AND valid_from <= ?
          AND (valid_to IS NULL OR valid_to > ?)
        """,
        (nyni, user_id, role["id"], nyni, nyni),
    )
    db.commit()
    return True, "Role byla odebrána."


def seznam_uzivatelu_s_rolemi(db: sqlite3.Connection) -> list[dict]:
    """Vrátí seznam uživatelů včetně jejich aktuálně platných rolí."""
    cols = [c[1] for c in db.execute("PRAGMA table_info(users)").fetchall()]
    select_cols = ["id", "username", "email"]
    if "current_streak" in cols:
        select_cols.append("current_streak")
    if "friend_code" in cols:
        select_cols.append("friend_code")
    if "created_at" in cols:
        select_cols.append("created_at")

    radky = db.execute(
        f"SELECT {', '.join(select_cols)} FROM users ORDER BY id ASC"
    ).fetchall()

    vysledek: list[dict] = []
    for r in radky:
        u = dict(r)
        u["roles"] = aktualni_role(db, int(u["id"]))
        vysledek.append(u)
    return vysledek
