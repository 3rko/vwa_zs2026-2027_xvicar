import sqlite3
from typing import Optional


def vsechny_cviky(
    db: sqlite3.Connection,
    svalova_partie: Optional[str] = None,
    user_id: Optional[int] = None,
    is_admin: bool = False,
    author_filter: Optional[str] = None,
    search: Optional[str] = None,
) -> list[dict]:
    """
    Vrátí cviky viditelné pro daný kontext včetně jména autora (author_username):
    - admin vidí všechny cviky a může filtrovat podle autora, typu (globální/soukromé), partie i názvu,
    - přihlášený běžný uživatel vidí globální cviky (is_global = 1) a své vlastní soukromé cviky,
    - nepřihlášený uživatel vidí pouze globální cviky.
    """
    podminky: list[str] = []
    parametry: list[object] = []

    if not is_admin:
        if user_id is not None:
            podminky.append("(COALESCE(e.is_global, 1) = 1 OR e.created_by_user_id = ?)")
            parametry.append(user_id)
        else:
            podminky.append("COALESCE(e.is_global, 1) = 1")
    else:
        clean_author = (author_filter or "ALL").strip()
        if clean_author == "GLOBAL":
            podminky.append("COALESCE(e.is_global, 1) = 1")
        elif clean_author == "CUSTOM":
            podminky.append("COALESCE(e.is_global, 1) = 0")
        elif clean_author.isdigit():
            podminky.append("e.created_by_user_id = ?")
            parametry.append(int(clean_author))

    if svalova_partie and svalova_partie != "ALL":
        podminky.append("e.muscle_group = ?")
        parametry.append(svalova_partie)

    if search and search.strip():
        podminky.append("(LOWER(e.name) LIKE ? OR LOWER(COALESCE(u.username, '')) LIKE ?)")
        vzor = f"%{search.strip().lower()}%"
        parametry.extend([vzor, vzor])

    where_sql = f"WHERE {' AND '.join(podminky)}" if podminky else ""
    return db.execute(
        f"""
        SELECT e.*, u.username AS author_username
        FROM exercises e
        LEFT JOIN users u ON u.id = e.created_by_user_id
        {where_sql}
        ORDER BY COALESCE(e.is_global, 1) DESC, e.muscle_group ASC, e.name ASC
        """,
        parametry,
    ).fetchall()


def autori_cviku(db: sqlite3.Connection) -> list[dict]:
    """Vrátí seznam uživatelů, kteří vytvořili alespoň jeden cvik (pro admin filtr)."""
    return db.execute(
        """
        SELECT DISTINCT u.id, u.username
        FROM exercises e
        JOIN users u ON u.id = e.created_by_user_id
        ORDER BY u.username ASC
        """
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


def uprav_cvik(
    db: sqlite3.Connection,
    exercise_id: int,
    name: str,
    muscle_group: str,
    description: str = "",
    equipment_type: str = "barbell",
    is_global: Optional[int] = None,
) -> tuple[bool, str]:
    """Upraví libovolný cvik v katalogu (určeno pro admin roli)."""
    clean_name = name.strip()
    clean_muscle = muscle_group.strip()
    clean_desc = description.strip()
    clean_eq = equipment_type if equipment_type in ("barbell", "dumbbell", "bodyweight") else "barbell"
    weighted_flag = 0 if clean_eq == "bodyweight" else 1

    if len(clean_name) < 2 or not clean_muscle:
        return False, "Název cviku musí mít alespoň 2 znaky."

    existujici = db.execute("SELECT * FROM exercises WHERE id = ?", (exercise_id,)).fetchone()
    if not existujici:
        return False, "Cvik nebyl nalezen."

    novy_global = existujici["is_global"] if is_global is None else (1 if is_global else 0)

    try:
        db.execute(
            """
            UPDATE exercises
            SET name = ?, muscle_group = ?, description = ?, is_weighted = ?, equipment_type = ?, is_global = ?
            WHERE id = ?
            """,
            (clean_name, clean_muscle, clean_desc, weighted_flag, clean_eq, novy_global, exercise_id),
        )
        return True, "Cvik byl úspěšně upraven."
    except sqlite3.IntegrityError:
        return False, "Globální cvik s tímto názvem již existuje."


def uprav_vlastni_cvik(
    db: sqlite3.Connection,
    exercise_id: int,
    user_id: int,
    name: str,
    muscle_group: str,
    description: str = "",
    equipment_type: str = "barbell",
) -> tuple[bool, str]:
    """Upraví cvik pouze pokud patří danému uživateli a není globální."""
    clean_name = name.strip()
    clean_muscle = muscle_group.strip()
    clean_desc = description.strip()
    clean_eq = equipment_type if equipment_type in ("barbell", "dumbbell", "bodyweight") else "barbell"
    weighted_flag = 0 if clean_eq == "bodyweight" else 1

    if len(clean_name) < 2 or not clean_muscle:
        return False, "Název cviku musí mít alespoň 2 znaky."

    existujici = db.execute(
        """
        SELECT id FROM exercises
        WHERE id = ? AND created_by_user_id = ? AND COALESCE(is_global, 1) = 0
        """,
        (exercise_id, user_id),
    ).fetchone()
    if not existujici:
        return False, "Můžete upravovat pouze své vlastní soukromé cviky."

    db.execute(
        """
        UPDATE exercises
        SET name = ?, muscle_group = ?, description = ?, is_weighted = ?, equipment_type = ?
        WHERE id = ? AND created_by_user_id = ? AND COALESCE(is_global, 1) = 0
        """,
        (clean_name, clean_muscle, clean_desc, weighted_flag, clean_eq, exercise_id, user_id),
    )
    return True, "Vlastní cvik byl upraven."


def smaz_vlastni_cvik(
    db: sqlite3.Connection,
    exercise_id: int,
    user_id: int,
) -> tuple[bool, str]:
    """Smaže cvik pouze pokud patří danému uživateli a není globální."""
    existujici = db.execute(
        """
        SELECT id FROM exercises
        WHERE id = ? AND created_by_user_id = ? AND COALESCE(is_global, 1) = 0
        """,
        (exercise_id, user_id),
    ).fetchone()
    if not existujici:
        return False, "Můžete mazat pouze své vlastní soukromé cviky."

    dotcene_sablony = db.execute(
        "SELECT DISTINCT template_id FROM template_exercises WHERE exercise_id = ?",
        (exercise_id,),
    ).fetchall()

    db.execute("DELETE FROM template_exercises WHERE exercise_id = ?", (exercise_id,))
    db.execute("DELETE FROM workout_sets WHERE exercise_id = ?", (exercise_id,))

    for s in dotcene_sablony:
        t_id = s["template_id"]
        zbyvajici = db.execute(
            "SELECT id FROM template_exercises WHERE template_id = ? ORDER BY order_index ASC, id ASC",
            (t_id,),
        ).fetchall()
        for poradi, polozka in enumerate(zbyvajici, start=1):
            db.execute(
                "UPDATE template_exercises SET order_index = ? WHERE id = ?",
                (poradi, polozka["id"]),
            )

    db.execute(
        "DELETE FROM exercises WHERE id = ? AND created_by_user_id = ? AND COALESCE(is_global, 1) = 0",
        (exercise_id, user_id),
    )
    return True, "Vlastní cvik byl smazán."


def smaz_cvik(db: sqlite3.Connection, exercise_id: int) -> tuple[bool, str]:
    """
    Smaže cvik z katalogu kdykoli (určeno pro admin roli).
    Nejprve odebere cvik ze všech šablon (a přepočítá jejich pořadí) i z navázaných sérií,
    aby nedošlo k chybě cizího klíče (ON DELETE RESTRICT).
    """
    existujici = db.execute("SELECT id FROM exercises WHERE id = ?", (exercise_id,)).fetchone()
    if not existujici:
        return False, "Cvik nebyl nalezen."

    dotcene_sablony = db.execute(
        "SELECT DISTINCT template_id FROM template_exercises WHERE exercise_id = ?",
        (exercise_id,),
    ).fetchall()

    db.execute("DELETE FROM template_exercises WHERE exercise_id = ?", (exercise_id,))
    db.execute("DELETE FROM workout_sets WHERE exercise_id = ?", (exercise_id,))

    for s in dotcene_sablony:
        t_id = s["template_id"]
        zbyvajici = db.execute(
            "SELECT id FROM template_exercises WHERE template_id = ? ORDER BY order_index ASC, id ASC",
            (t_id,),
        ).fetchall()
        for poradi, polozka in enumerate(zbyvajici, start=1):
            db.execute(
                "UPDATE template_exercises SET order_index = ? WHERE id = ?",
                (poradi, polozka["id"]),
            )

    db.execute("DELETE FROM exercises WHERE id = ?", (exercise_id,))
    db.commit()
    return True, "Cvik byl smazán ze systému i ze všech šablon."
