import sqlite3
from typing import Optional


def _ma_sloupec(db: sqlite3.Connection, tabulka: str, sloupec: str) -> bool:
    cols = [r[1] for r in db.execute(f"PRAGMA table_info({tabulka})").fetchall()]
    return sloupec in cols


def vsechny_cviky(
    db: sqlite3.Connection,
    svalova_partie: Optional[str] = None,
    user_id: Optional[int] = None,
    is_admin: bool = False,
    author_filter: Optional[str] = None,
    search: Optional[str] = None,
) -> list[dict]:
    """Vrátí cviky z katalogu s podporou filtrování podle partie, autora, viditelnosti a hledání."""
    has_eq = _ma_sloupec(db, "exercises", "equipment_type")
    has_global = _ma_sloupec(db, "exercises", "is_global")
    has_author = _ma_sloupec(db, "exercises", "created_by_user_id")

    select_parts = [
        "e.id",
        "e.name",
        "e.muscle_group",
        "e.description",
        "e.is_weighted",
        "COALESCE(e.equipment_type, 'barbell') AS equipment_type" if has_eq else "'barbell' AS equipment_type",
        "COALESCE(e.is_global, 1) AS is_global" if has_global else "1 AS is_global",
        "e.created_by_user_id" if has_author else "NULL AS created_by_user_id",
        "COALESCE(u.username, 'Systém') AS author_username" if has_author else "'Systém' AS author_username",
    ]

    from_sql = "FROM exercises e"
    if has_author:
        from_sql += " LEFT JOIN users u ON u.id = e.created_by_user_id"

    podminky: list[str] = []
    parametry: list[object] = []

    if not is_admin and has_global and has_author:
        if user_id is not None:
            podminky.append("(COALESCE(e.is_global, 1) = 1 OR e.created_by_user_id = ?)")
            parametry.append(int(user_id))
        else:
            podminky.append("COALESCE(e.is_global, 1) = 1")
    elif is_admin and author_filter and author_filter != "ALL":
        if author_filter == "GLOBAL" and has_global:
            podminky.append("COALESCE(e.is_global, 1) = 1")
        elif author_filter == "CUSTOM" and has_global:
            podminky.append("COALESCE(e.is_global, 1) = 0")
        elif str(author_filter).isdigit() and has_author:
            podminky.append("e.created_by_user_id = ?")
            parametry.append(int(author_filter))

    if svalova_partie and svalova_partie != "ALL":
        podminky.append("e.muscle_group = ?")
        parametry.append(svalova_partie)

    if search and search.strip():
        vzor = f"%{search.strip().lower()}%"
        podminky.append("(LOWER(e.name) LIKE ? OR LOWER(COALESCE(e.description, '')) LIKE ?)")
        parametry.extend([vzor, vzor])

    where_sql = (" WHERE " + " AND ".join(podminky)) if podminky else ""
    sql = f"SELECT {', '.join(select_parts)} {from_sql}{where_sql} ORDER BY e.muscle_group, e.name"
    rows = db.execute(sql, parametry).fetchall()
    return [dict(r) for r in rows]


def vytvor_cvik(
    db: sqlite3.Connection,
    name: str,
    muscle_group: str,
    description: str = "",
    is_weighted: int = 1,
    equipment_type: str = "barbell",
    is_global: int = 1,
    created_by_user_id: Optional[int] = None,
) -> int:
    """Vloží nový cvik do katalogu."""
    has_eq = _ma_sloupec(db, "exercises", "equipment_type")
    has_global = _ma_sloupec(db, "exercises", "is_global")
    has_author = _ma_sloupec(db, "exercises", "created_by_user_id")

    sloupce = ["name", "muscle_group", "description", "is_weighted"]
    hodnoty: list[object] = [
        name.strip(),
        muscle_group.strip(),
        description.strip(),
        1 if is_weighted else 0,
    ]

    if has_eq:
        sloupce.append("equipment_type")
        hodnoty.append(equipment_type or "barbell")
    if has_global:
        sloupce.append("is_global")
        hodnoty.append(1 if is_global else 0)
    if has_author:
        sloupce.append("created_by_user_id")
        hodnoty.append(created_by_user_id)

    placeholders = ", ".join("?" for _ in sloupce)
    cur = db.execute(
        f"INSERT INTO exercises ({', '.join(sloupce)}) VALUES ({placeholders})",
        hodnoty,
    )
    db.commit()
    return int(cur.lastrowid)


def uprav_cvik(
    db: sqlite3.Connection,
    exercise_id: int,
    name: str,
    muscle_group: str,
    description: str = "",
    equipment_type: str = "barbell",
    is_global: Optional[int] = None,
) -> bool:
    """Upraví existující cvik v katalogu."""
    existuje = db.execute("SELECT id FROM exercises WHERE id = ?", (exercise_id,)).fetchone()
    if not existuje:
        return False

    set_casti = ["name = ?", "muscle_group = ?", "description = ?", "is_weighted = ?"]
    params: list[object] = [
        name.strip(),
        muscle_group.strip(),
        description.strip(),
        0 if equipment_type == "bodyweight" else 1,
    ]

    if _ma_sloupec(db, "exercises", "equipment_type"):
        set_casti.append("equipment_type = ?")
        params.append(equipment_type or "barbell")

    if is_global is not None and _ma_sloupec(db, "exercises", "is_global"):
        set_casti.append("is_global = ?")
        params.append(1 if is_global else 0)

    params.append(exercise_id)
    db.execute(f"UPDATE exercises SET {', '.join(set_casti)} WHERE id = ?", params)
    db.commit()
    return True


def uprav_globalni_cvik(
    db: sqlite3.Connection,
    exercise_id: int,
    name: str,
    muscle_group: str,
    description: str = "",
    equipment_type: str = "barbell",
) -> bool:
    return uprav_cvik(
        db=db,
        exercise_id=exercise_id,
        name=name,
        muscle_group=muscle_group,
        description=description,
        equipment_type=equipment_type,
    )


def smaz_cvik(db: sqlite3.Connection, exercise_id: int) -> tuple[bool, str]:
    """Odstraní cvik z katalogu a uklidí vazby v šablonách/sériích."""
    existuje = db.execute("SELECT id FROM exercises WHERE id = ?", (exercise_id,)).fetchone()
    if not existuje:
        return False, "Cvik nebyl nalezen."

    try:
        dotcene_sablony = [
            r["template_id"]
            for r in db.execute(
                "SELECT DISTINCT template_id FROM template_exercises WHERE exercise_id = ?",
                (exercise_id,),
            ).fetchall()
        ]
        db.execute("DELETE FROM template_exercises WHERE exercise_id = ?", (exercise_id,))
        db.execute("DELETE FROM workout_sets WHERE exercise_id = ?", (exercise_id,))
        db.execute("DELETE FROM exercises WHERE id = ?", (exercise_id,))

        for tpl_id in dotcene_sablony:
            polozky = db.execute(
                "SELECT id FROM template_exercises WHERE template_id = ? ORDER BY order_index ASC, id ASC",
                (tpl_id,),
            ).fetchall()
            for idx, p in enumerate(polozky, start=1):
                db.execute("UPDATE template_exercises SET order_index = ? WHERE id = ?", (idx, p["id"]))

        db.commit()
        return True, "Cvik byl smazán."
    except sqlite3.IntegrityError:
        db.rollback()
        return False, "Cvik nelze smazat kvůli navázaným záznamům."


def smaz_globalni_cvik(db: sqlite3.Connection, exercise_id: int) -> tuple[bool, str]:
    return smaz_cvik(db, exercise_id)
