import sqlite3
from typing import Optional


def vsechny_cviky(db: sqlite3.Connection, svalova_partie: Optional[str] = None) -> list[dict]:
    """Vrátí cviky z katalogu, volitelně filtrované podle svalové partie."""
    if svalova_partie and svalova_partie != "ALL":
        return db.execute(
            "SELECT * FROM exercises WHERE muscle_group = ? ORDER BY name",
            (svalova_partie,),
        ).fetchall()
    return db.execute("SELECT * FROM exercises ORDER BY muscle_group, name").fetchall()


def vytvor_cvik(
    db: sqlite3.Connection,
    name: str,
    muscle_group: str,
    description: str = "",
    is_weighted: int = 1,
) -> dict:
    """Přidá nový cvik do databáze cviků."""
    cur = db.execute(
        """
        INSERT INTO exercises (name, muscle_group, description, is_weighted, is_global)
        VALUES (?, ?, ?, ?, 1)
        """,
        (name.strip(), muscle_group.strip(), description.strip(), 1 if is_weighted else 0),
    )
    return db.execute("SELECT * FROM exercises WHERE id = ?", (cur.lastrowid,)).fetchone()
