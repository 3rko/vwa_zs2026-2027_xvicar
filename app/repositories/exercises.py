import sqlite3
from typing import Optional


def vsechny_cviky(db: sqlite3.Connection) -> list[dict]:
    return db.execute(
        "SELECT * FROM exercises ORDER BY muscle_group, name"
    ).fetchall()


def vytvor_cvik(
    db: sqlite3.Connection,
    name: str,
    muscle_group: str,
    description: str = "",
    is_weighted: int = 1,
    equipment_type: str = "barbell",
) -> dict:
    povoleny_typ = (
        equipment_type
        if equipment_type in ("barbell", "dumbbell", "bodyweight")
        else "barbell"
    )
    vaha_priznak = 0 if povoleny_typ == "bodyweight" else (1 if is_weighted else 0)

    cur = db.execute(
        """
        INSERT INTO exercises (name, muscle_group, description, is_weighted, equipment_type)
        VALUES (?, ?, ?, ?, ?)
        """,
        (name.strip(), muscle_group.strip(), description.strip(), vaha_priznak, povoleny_typ),
    )
    return db.execute(
        "SELECT * FROM exercises WHERE id = ?",
        (cur.lastrowid,),
    ).fetchone()


def najdi_podle_id(db: sqlite3.Connection, exercise_id: int) -> Optional[dict]:
    return db.execute(
        "SELECT * FROM exercises WHERE id = ?",
        (exercise_id,),
    ).fetchone()
