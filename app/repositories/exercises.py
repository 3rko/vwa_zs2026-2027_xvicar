import sqlite3
from typing import Optional


def vsechny_cviky(db: sqlite3.Connection, svalova_partie: Optional[str] = None) -> list[dict]:
    """Vrátí unikátní cviky z katalogu, volitelně filtrované podle svalové partie."""
    if svalova_partie and svalova_partie != "ALL":
        return db.execute(
            """
            SELECT *
            FROM exercises
            WHERE id IN (
                SELECT MIN(id)
                FROM exercises
                WHERE muscle_group = ?
                GROUP BY LOWER(TRIM(name))
            )
            ORDER BY muscle_group, name
            """,
            (svalova_partie,),
        ).fetchall()

    return db.execute(
        """
        SELECT *
        FROM exercises
        WHERE id IN (
            SELECT MIN(id)
            FROM exercises
            GROUP BY LOWER(TRIM(name))
        )
        ORDER BY muscle_group, name
        """
    ).fetchall()


def vytvor_cvik(
    db: sqlite3.Connection,
    name: str,
    muscle_group: str,
    description: str = "",
    is_weighted: int = 1,
    equipment_type: str = "barbell",
) -> dict:
    """Přidá nový cvik do databáze cviků (pokud už se stejným názvem neexistuje)."""
    existujici = db.execute(
        "SELECT * FROM exercises WHERE LOWER(TRIM(name)) = LOWER(TRIM(?)) ORDER BY id ASC LIMIT 1",
        (name,),
    ).fetchone()
    if existujici:
        return existujici

    povoleny_typ = (
        equipment_type
        if equipment_type in ("barbell", "dumbbell", "bodyweight")
        else "barbell"
    )
    vaha_priznak = 0 if povoleny_typ == "bodyweight" else (1 if is_weighted else 0)

    cur = db.execute(
        """
        INSERT INTO exercises (name, muscle_group, description, is_weighted, equipment_type, is_global)
        VALUES (?, ?, ?, ?, ?, 1)
        """,
        (name.strip(), muscle_group.strip(), description.strip(), vaha_priznak, povoleny_typ),
    )
    return db.execute(
        "SELECT * FROM exercises WHERE id = ?",
        (cur.lastrowid,),
    ).fetchone()


def najdi_podle_id(db: sqlite3.Connection, exercise_id: int) -> Optional[dict]:
    """Najde cvik podle jeho ID."""
    return db.execute(
        "SELECT * FROM exercises WHERE id = ?",
        (exercise_id,),
    ).fetchone()
