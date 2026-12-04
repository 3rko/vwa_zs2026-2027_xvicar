import sqlite3
from typing import Optional


def _friendships_cols(db: sqlite3.Connection) -> tuple[str, str]:
    """Vrátí (sender_col, receiver_col) podle aktuálního schématu tabulky friendships."""
    cols = {r["name"] for r in db.execute("PRAGMA table_info(friendships)").fetchall()}
    if "requester_id" in cols and "addressee_id" in cols:
        return "requester_id", "addressee_id"
    return "user_id", "friend_id"


def najdi_podle_kodu(db: sqlite3.Connection, friend_code: str) -> Optional[sqlite3.Row]:
    kod = (friend_code or "").strip().upper()
    if not kod:
        return None
    return db.execute(
        "SELECT * FROM users WHERE UPPER(friend_code) = ?",
        (kod,),
    ).fetchone()


def posli_zadost(db: sqlite3.Connection, requester_id: int, friend_code: str) -> tuple[bool, str]:
    cil = najdi_podle_kodu(db, friend_code)
    if cil is None:
        return False, "Uživatel se zadaným kódem nebyl nalezen."

    addressee_id = int(cil["id"])
    if addressee_id == requester_id:
        return False, "Nemůžete přidat sami sebe."

    s_col, r_col = _friendships_cols(db)
    existujici = db.execute(
        f"""
        SELECT id, status FROM friendships
        WHERE ({s_col} = ? AND {r_col} = ?)
           OR ({s_col} = ? AND {r_col} = ?)
        """,
        (requester_id, addressee_id, addressee_id, requester_id),
    ).fetchone()

    if existujici:
        if existujici["status"] == "accepted":
            return False, "Tento uživatel už je ve vašem seznamu přátel."
        return False, "Žádost o přátelství již čeká na vyřízení."

    db.execute(
        f"""
        INSERT INTO friendships ({s_col}, {r_col}, status)
        VALUES (?, ?, 'pending')
        """,
        (requester_id, addressee_id),
    )
    db.commit()
    return True, "Žádost o přátelství byla odeslána."


def prichozi_zadosti(db: sqlite3.Connection, user_id: int) -> list[dict]:
    s_col, r_col = _friendships_cols(db)
    rows = db.execute(
        f"""
        SELECT f.id, f.{s_col} AS requester_id, f.{r_col} AS addressee_id,
               f.status, f.created_at,
               u.username, u.current_streak, u.friend_code
        FROM friendships f
        JOIN users u ON u.id = f.{s_col}
        WHERE f.{r_col} = ? AND f.status = 'pending'
        ORDER BY f.created_at DESC, f.id DESC
        """,
        (user_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def prijmi_zadost(db: sqlite3.Connection, friendship_id: int, user_id: int) -> bool:
    _, r_col = _friendships_cols(db)
    cur = db.execute(
        f"""
        UPDATE friendships
        SET status = 'accepted'
        WHERE id = ? AND {r_col} = ? AND status = 'pending'
        """,
        (friendship_id, user_id),
    )
    db.commit()
    return cur.rowcount > 0


def odmitni_nebo_zrus(db: sqlite3.Connection, friendship_id: int, user_id: int) -> bool:
    s_col, r_col = _friendships_cols(db)
    cur = db.execute(
        f"""
        DELETE FROM friendships
        WHERE id = ? AND ({s_col} = ? OR {r_col} = ?)
        """,
        (friendship_id, user_id, user_id),
    )
    db.commit()
    return cur.rowcount > 0


def zebricek_pratel(db: sqlite3.Connection, user_id: int) -> list[dict]:
    s_col, r_col = _friendships_cols(db)
    pratele_rows = db.execute(
        f"""
        SELECT DISTINCT u.id, u.username,
               COALESCE(u.current_streak, 0) AS current_streak,
               u.last_streak_date, u.friend_code
        FROM friendships f
        JOIN users u ON u.id = CASE
            WHEN f.{s_col} = ? THEN f.{r_col}
            ELSE f.{s_col}
        END
        WHERE (f.{s_col} = ? OR f.{r_col} = ?)
          AND f.status = 'accepted'
        """,
        (user_id, user_id, user_id),
    ).fetchall()

    vysledek: list[dict] = []
    for r in pratele_rows:
        item = dict(r)
        item["je_ja"] = False
        item["je_pritel"] = True
        vysledek.append(item)

    ja_row = db.execute(
        """
        SELECT id, username,
               COALESCE(current_streak, 0) AS current_streak,
               last_streak_date, friend_code
        FROM users
        WHERE id = ?
        """,
        (user_id,),
    ).fetchone()

    if ja_row is not None:
        ja = dict(ja_row)
        ja["je_ja"] = True
        ja["je_pritel"] = False
        vysledek.append(ja)

    vysledek.sort(
        key=lambda x: (
            -int(x.get("current_streak") or 0),
            str(x.get("username") or "").lower(),
        )
    )
    return vysledek
