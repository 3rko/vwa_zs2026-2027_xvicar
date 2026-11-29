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
    """Vrátí seznam cviků v dané šabloně včetně názvu a svalové partie."""
    return db.execute(
        """
        SELECT te.id, te.order_index, te.target_sets, te.target_reps,
               e.id AS exercise_id, e.name, e.muscle_group, e.is_weighted
        FROM template_exercises te
        JOIN exercises e ON e.id = te.exercise_id
        WHERE te.template_id = ?
        ORDER BY te.order_index
        """,
        (template_id,),
    ).fetchall()


def zkopiruj_sablonu(db: sqlite3.Connection, zdrojova_id: int, cilovy_user_id: int) -> Optional[int]:
    """Zkopíruje systémovou (nebo sdílenou) šablonu i se všemi cviky do profilu uživatele."""
    zdroj = podle_id(db, zdrojova_id)
    if zdroj is None:
        return None

    novy_token = secrets.token_urlsafe(8)
    cur = db.execute(
        """
        INSERT INTO workout_templates (user_id, name, description, focus, is_public, share_token)
        VALUES (?, ?, ?, ?, 0, ?)
        """,
        (cilovy_user_id, f"{zdroj['name']} (Kopie)", zdroj["description"], zdroj["focus"], novy_token),
    )
    nova_id = cur.lastrowid

    cviky = db.execute(
        "SELECT exercise_id, order_index, target_sets, target_reps FROM template_exercises WHERE template_id = ?",
        (zdrojova_id,),
    ).fetchall()

    for c in cviky:
        db.execute(
            """
            INSERT INTO template_exercises (template_id, exercise_id, order_index, target_sets, target_reps)
            VALUES (?, ?, ?, ?, ?)
            """,
            (nova_id, c["exercise_id"], c["order_index"], c["target_sets"], c["target_reps"]),
        )

    return nova_id
