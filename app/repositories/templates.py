import secrets
import sqlite3
from typing import Optional


def systemove_sablony(db: sqlite3.Connection) -> list[dict]:
    """Vrátí všechny oficiální systémové šablony (user_id IS NULL)."""
    return db.execute(
        "SELECT * FROM workout_templates WHERE user_id IS NULL ORDER BY id"
    ).fetchall()


def uzivatelovy_sablony(db: sqlite3.Connection, user_id: int) -> list[dict]:
    """Vrátí všechny šablony patřící konkrétnímu uživateli."""
    return db.execute(
        "SELECT * FROM workout_templates WHERE user_id = ? ORDER BY created_at DESC",
        (user_id,),
    ).fetchall()


def podle_id(db: sqlite3.Connection, template_id: int) -> Optional[dict]:
    return db.execute(
        "SELECT * FROM workout_templates WHERE id = ?",
        (template_id,),
    ).fetchone()


def cviky_v_sablone(db: sqlite3.Connection, template_id: int) -> list[dict]:
    """Vrátí seznam cviků v dané šabloně včetně názvu, partie, sérií, opakování a váhy."""
    return db.execute(
        """
        SELECT te.id, te.order_index, te.target_sets, te.target_reps,
               COALESCE(te.target_weight_kg, 0) AS target_weight_kg,
               e.id AS exercise_id, e.name, e.muscle_group, e.is_weighted,
               COALESCE(e.equipment_type, 'barbell') AS equipment_type
        FROM template_exercises te
        JOIN exercises e ON e.id = te.exercise_id
        WHERE te.template_id = ?
        ORDER BY te.order_index ASC, te.id ASC
        """,
        (template_id,),
    ).fetchall()


def vytvor_sablonu(
    db: sqlite3.Connection,
    user_id: int,
    name: str,
    description: str = "",
    focus: str = "Full Body",
    rest_seconds: int = 90,
) -> int:
    """Vytvoří novou uživatelskou šablonu a vrátí její ID."""
    token = secrets.token_urlsafe(8)
    cur = db.execute(
        """
        INSERT INTO workout_templates (user_id, name, description, focus, rest_seconds, is_public, share_token)
        VALUES (?, ?, ?, ?, ?, 0, ?)
        """,
        (
            user_id,
            name.strip(),
            description.strip(),
            focus.strip() or "Full Body",
            max(15, min(600, int(rest_seconds or 90))),
            token,
        ),
    )
    db.commit()
    return cur.lastrowid


def uprav_sablonu(
    db: sqlite3.Connection,
    template_id: int,
    name: str,
    description: str = "",
    focus: str = "Full Body",
    rest_seconds: int = 90,
) -> None:
    """Upraví základní parametry šablony."""
    db.execute(
        """
        UPDATE workout_templates
        SET name = ?, description = ?, focus = ?, rest_seconds = ?
        WHERE id = ?
        """,
        (
            name.strip(),
            description.strip(),
            focus.strip() or "Full Body",
            max(15, min(600, int(rest_seconds or 90))),
            template_id,
        ),
    )
    db.commit()


def zkopiruj_sablonu(db: sqlite3.Connection, zdrojova_id: int, cilovy_user_id: int) -> Optional[int]:
    """Zkopíruje šablonu i se všemi cviky včetně cílové váhy do profilu uživatele."""
    zdroj = podle_id(db, zdrojova_id)
    if zdroj is None:
        return None

    novy_token = secrets.token_urlsafe(8)
    cur = db.execute(
        """
        INSERT INTO workout_templates (user_id, name, description, focus, rest_seconds, is_public, share_token)
        VALUES (?, ?, ?, ?, ?, 0, ?)
        """,
        (
            cilovy_user_id,
            f"{zdroj['name']} (Kopie)",
            zdroj["description"],
            zdroj["focus"],
            zdroj["rest_seconds"] if "rest_seconds" in zdroj.keys() and zdroj["rest_seconds"] else 90,
            novy_token,
        ),
    )
    nova_id = cur.lastrowid

    cviky = db.execute(
        """
        SELECT exercise_id, order_index, target_sets, target_reps, COALESCE(target_weight_kg, 0) AS target_weight_kg
        FROM template_exercises
        WHERE template_id = ?
        ORDER BY order_index ASC, id ASC
        """,
        (zdrojova_id,),
    ).fetchall()

    for c in cviky:
        db.execute(
            """
            INSERT INTO template_exercises (template_id, exercise_id, order_index, target_sets, target_reps, target_weight_kg)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                nova_id,
                c["exercise_id"],
                c["order_index"],
                c["target_sets"],
                c["target_reps"],
                c["target_weight_kg"],
            ),
        )

    db.commit()
    return nova_id


def pridej_cvik_do_sablony(
    db: sqlite3.Connection,
    template_id: int,
    exercise_id: int,
    target_sets: int = 3,
    target_reps: str = "8-12",
    target_weight_kg: float = 0.0,
) -> None:
    """Přidá cvik na konec šablony."""
    max_order = db.execute(
        "SELECT COALESCE(MAX(order_index), 0) AS max_ord FROM template_exercises WHERE template_id = ?",
        (template_id,),
    ).fetchone()["max_ord"]

    db.execute(
        """
        INSERT INTO template_exercises (template_id, exercise_id, order_index, target_sets, target_reps, target_weight_kg)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            template_id,
            exercise_id,
            int(max_order) + 1,
            max(1, int(target_sets or 3)),
            str(target_reps).strip() or "8-12",
            max(0.0, float(target_weight_kg or 0.0)),
        ),
    )
    db.commit()


def uprav_polozku_sablony(
    db: sqlite3.Connection,
    item_id: int,
    template_id: int,
    target_sets: int,
    target_reps: str,
    target_weight_kg: float = 0.0,
) -> None:
    """Upraví parametry jedné položky v šabloně."""
    db.execute(
        """
        UPDATE template_exercises
        SET target_sets = ?, target_reps = ?, target_weight_kg = ?
        WHERE id = ? AND template_id = ?
        """,
        (
            max(1, int(target_sets or 3)),
            str(target_reps).strip() or "8-12",
            max(0.0, float(target_weight_kg or 0.0)),
            item_id,
            template_id,
        ),
    )
    db.commit()


def uloz_vsechny_polozky_sablony(
    db: sqlite3.Connection,
    template_id: int,
    polozky_data: list[tuple[int, int, str, float]],
) -> None:
    """Hromadně uloží série, opakování a váhu pro všechny předané položky šablony."""
    for item_id, target_sets, target_reps, target_weight_kg in polozky_data:
        db.execute(
            """
            UPDATE template_exercises
            SET target_sets = ?, target_reps = ?, target_weight_kg = ?
            WHERE id = ? AND template_id = ?
            """,
            (
                max(1, int(target_sets)),
                str(target_reps).strip() or "8-12",
                max(0.0, float(target_weight_kg)),
                int(item_id),
                int(template_id),
            ),
        )
    db.commit()


def posun_polozku_sablony(
    db: sqlite3.Connection,
    item_id: int,
    template_id: int,
    direction: str,
) -> None:
    """Posune položku v šabloně nahoru nebo dolů."""
    polozky = db.execute(
        "SELECT id, order_index FROM template_exercises WHERE template_id = ? ORDER BY order_index ASC, id ASC",
        (template_id,),
    ).fetchall()

    idx = next((i for i, p in enumerate(polozky) if p["id"] == item_id), None)
    if idx is None:
        return

    cil_idx = idx - 1 if direction == "up" else idx + 1
    if cil_idx < 0 or cil_idx >= len(polozky):
        return

    polozky[idx], polozky[cil_idx] = polozky[cil_idx], polozky[idx]
    for poradi, p in enumerate(polozky, start=1):
        db.execute(
            "UPDATE template_exercises SET order_index = ? WHERE id = ? AND template_id = ?",
            (poradi, p["id"], template_id),
        )
    db.commit()


def odeber_polozku_sablony(db: sqlite3.Connection, item_id: int, template_id: int) -> None:
    """Odebere položku ze šablony a přepočítá pořadí."""
    db.execute(
        "DELETE FROM template_exercises WHERE id = ? AND template_id = ?",
        (item_id, template_id),
    )
    zbyvajici = db.execute(
        "SELECT id FROM template_exercises WHERE template_id = ? ORDER BY order_index ASC, id ASC",
        (template_id,),
    ).fetchall()
    for poradi, z in enumerate(zbyvajici, start=1):
        db.execute(
            "UPDATE template_exercises SET order_index = ? WHERE id = ? AND template_id = ?",
            (poradi, z["id"], template_id),
        )
    db.commit()

def doporucena_sablona_pro_frekvenci(db: sqlite3.Connection, pocet_dni: int) -> Optional[dict]:
    """Doporučí systémovou šablonu podle počtu tréninkových dnů v týdnu."""
    sablony = systemove_sablony(db)
    if not sablony:
        return None

    if pocet_dni <= 3:
        cil_token = "SYS-FB-3X"
    elif pocet_dni == 4:
        cil_token = "SYS-UPPER-BODY"
    else:
        cil_token = "SYS-PPL-PUSH"

    for s in sablony:
        if s.get("share_token") == cil_token:
            return s
    return sablony[0]
