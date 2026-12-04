import sqlite3
from typing import Optional


def vsechny_cviky(
    db: sqlite3.Connection,
    svalova_partie: Optional[str] = None,
    user_id: Optional[int] = None,
    is_admin: bool = False,
) -> list[dict]:
    """
    Vrátí cviky viditelné pro daný kontext:
    - admin vidí všechny cviky,
    - přihlášený běžný uživatel vidí globální cviky (is_global = 1) a své vlastní soukromé cviky (created_by_user_id = user_id),
    - nepřihlášený uživatel vidí pouze globální cviky.
    """
    podminky: list[str] = []
    parametry: list[object] = []

    if not is_admin:
        if user_id is not None:
            podminky.append("(COALESCE(is_global, 1) = 1 OR created_by_user_id = ?)")
            parametry.append(user_id)
        else:
            podminky.append("COALESCE(is_global, 1) = 1")

    if svalova_partie and svalova_partie != "ALL":
        podminky.append("muscle_group = ?")
        parametry.append(svalova_partie)

    where_sql = f"WHERE {' AND '.join(podminky)}" if podminky else ""
    return db.execute(
        f"SELECT * FROM exercises {where_sql} ORDER BY COALESCE(is_global, 1) DESC, muscle_group, name",
        parametry,
    ).fetchall()


def vytvor_cvik(
    db: sqlite3.Connection,
    name: str,
    muscle_group: str,
    description: str = "",
    is_weighted: int = 1,
    equipment_type: str = "barbell",
    is_global: int = 0,
    created_by_user_id: Optional[int] = None,
) -> dict:
    """Vytvoří nový globální (pouze admin) nebo soukromý uživatelský cvik."""
    clean_name = name.strip()
    clean_muscle = muscle_group.strip()
    clean_desc = description.strip()
    clean_eq = equipment_type if equipment_type in ("barbell", "dumbbell", "bodyweight") else "barbell"
    global_flag = 1 if is_global else 0
    weighted_flag = 0 if clean_eq == "bodyweight" else (1 if is_weighted else 0)

    if global_flag == 1:
        existujici = db.execute(
            "SELECT * FROM exercises WHERE LOWER(name) = LOWER(?) AND COALESCE(is_global, 1) = 1",
            (clean_name,),
        ).fetchone()
        if existujici:
            return existujici

    cur = db.execute(
        """
        INSERT INTO exercises (name, muscle_group, description, is_weighted, equipment_type, is_global, created_by_user_id)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (clean_name, clean_muscle, clean_desc, weighted_flag, clean_eq, global_flag, created_by_user_id),
    )
    return db.execute("SELECT * FROM exercises WHERE id = ?", (cur.lastrowid,)).fetchone()


def uprav_globalni_cvik(
    db: sqlite3.Connection,
    exercise_id: int,
    name: str,
    muscle_group: str,
    description: str = "",
    equipment_type: str = "barbell",
) -> bool:
    """Upraví pouze existující globální cvik (určeno pro admin roli)."""
    clean_name = name.strip()
    clean_muscle = muscle_group.strip()
    clean_desc = description.strip()
    clean_eq = equipment_type if equipment_type in ("barbell", "dumbbell", "bodyweight") else "barbell"
    weighted_flag = 0 if clean_eq == "bodyweight" else 1

    if len(clean_name) < 2 or not clean_muscle:
        return False

    cur = db.execute(
        """
        UPDATE exercises
        SET name = ?, muscle_group = ?, description = ?, is_weighted = ?, equipment_type = ?
        WHERE id = ? AND COALESCE(is_global, 1) = 1
        """,
        (clean_name, clean_muscle, clean_desc, weighted_flag, clean_eq, exercise_id),
    )
    return cur.rowcount > 0


def smaz_globalni_cvik(db: sqlite3.Connection, exercise_id: int) -> tuple[bool, str]:
    """Smaže pouze globální cvik (určeno pro admin roli). Pokud je cvik použit v šablonách/trénincích, vrátí chybu."""
    try:
        cur = db.execute(
            "DELETE FROM exercises WHERE id = ? AND COALESCE(is_global, 1) = 1",
            (exercise_id,),
        )
        if cur.rowcount == 0:
            return False, "Globalni cvik nebyl nalezen."
        return True, "Globalni cvik byl smazan."
    except sqlite3.IntegrityError:
        return False, "Cvik nelze smazat, protoze je pouzit v sablonach nebo zaznamech treninku."
