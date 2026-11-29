import sqlite3
from typing import Optional


def najdi_podle_kodu(db: sqlite3.Connection, friend_code: str) -> Optional[dict]:
    return db.execute(
        "SELECT id, username, current_streak, friend_code FROM users WHERE UPPER(friend_code) = UPPER(?)",
        (friend_code.strip(),),
    ).fetchone()


def posli_zadost(db: sqlite3.Connection, user_id: int, friend_code: str) -> tuple[bool, str]:
    """Vytvoří žádost o přátelství podle friend_code. Vrátí (ok, zprava)."""
    cil = najdi_podle_kodu(db, friend_code)
    if cil is None:
        return False, "Uživatel se zadaným kódem přítele nebyl nalezen."

    friend_id = cil["id"]
    if friend_id == user_id:
        return False, "Nemůžete přidat sami sebe."

    existujici = db.execute(
        """
        SELECT id, status, user_id
        FROM friendships
        WHERE (user_id = ? AND friend_id = ?) OR (user_id = ? AND friend_id = ?)
        """,
        (user_id, friend_id, friend_id, user_id),
    ).fetchone()

    if existujici:
        if existujici["status"] == "accepted":
            return False, "S tímto uživatelem už jste přátelé."
        return False, "Žádost o přátelství mezi vámi už čeká na vyřízení."

    db.execute(
        "INSERT INTO friendships (user_id, friend_id, status) VALUES (?, ?, 'pending')",
        (user_id, friend_id),
    )
    return True, f"Žádost o přátelství byla odeslána uživateli {cil['username']}."


def prichozi_zadosti(db: sqlite3.Connection, user_id: int) -> list[dict]:
    """Vrátí čekající žádosti o přátelství adresované přihlášenému uživateli."""
    return db.execute(
        """
        SELECT f.id, f.created_at, u.username, u.current_streak, u.friend_code
        FROM friendships f
        JOIN users u ON u.id = f.user_id
        WHERE f.friend_id = ? AND f.status = 'pending'
        ORDER BY f.created_at DESC, f.id DESC
        """,
        (user_id,),
    ).fetchall()


def prijmi_zadost(db: sqlite3.Connection, friendship_id: int, user_id: int) -> bool:
    """Potvrdí příchozí žádost o přátelství (pouze pokud patří danému uživateli)."""
    cur = db.execute(
        "UPDATE friendships SET status = 'accepted' WHERE id = ? AND friend_id = ? AND status = 'pending'",
        (friendship_id, user_id),
    )
    return cur.rowcount > 0


def odmitni_nebo_zrus(db: sqlite3.Connection, friendship_id: int, user_id: int) -> bool:
    """Smaže žádost nebo zruší přátelství, pokud je uživatel jednou ze stran."""
    cur = db.execute(
        "DELETE FROM friendships WHERE id = ? AND (user_id = ? OR friend_id = ?)",
        (friendship_id, user_id, user_id),
    )
    return cur.rowcount > 0


def zebricek_pratel(db: sqlite3.Connection, user_id: int) -> list[dict]:
    """Vrátí přátele se statusem 'accepted' i samotného uživatele seřazené podle current_streak."""
    pratele = db.execute(
        """
        SELECT DISTINCT u.id, u.username, u.current_streak, u.last_streak_date, u.friend_code
        FROM friendships f
        JOIN users u ON u.id = CASE
            WHEN f.user_id = ? THEN f.friend_id
            ELSE f.user_id
        END
        WHERE (f.user_id = ? OR f.friend_id = ?)
          AND f.status = 'accepted'
        """,
        (user_id, user_id, user_id),
    ).fetchall()

    ja = db.execute(
        "SELECT id, username, current_streak, last_streak_date, friend_code FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()

    polozky = []
    if ja:
        ja["je_ja"] = True
        polozky.append(ja)

    for p in pratele:
        p["je_ja"] = False
        polozky.append(p)

    polozky.sort(key=lambda x: int(x.get("current_streak") or 0), reverse=True)
    return polozky
