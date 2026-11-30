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
        "SELECT * FROM workout_templates WHERE user_id = ? ORDER BY created_at DESC, id DESC",
        (user_id,),
    ).fetchall()


def podle_id(db: sqlite3.Connection, template_id: int) -> Optional[dict]:
    return db.execute(
        "SELECT * FROM workout_templates WHERE id = ?",
        (template_id,),
    ).fetchone()


def cviky_v_sablone(db: sqlite3.Connection, template_id: int) -> list[dict]:
    """Vrátí seznam cviků v dané šabloně seřazený podle order_index."""
    return db.execute(
        """
        SELECT te.id, te.template_id, te.exercise_id, te.order_index,
               te.target_sets, te.target_reps, te.target_weight_kg,
               e.name, e.muscle_group, e.is_weighted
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
    """Vytvoří novou vlastní šablonu uživatele a vrátí její ID."""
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
            focus.strip() or "Custom",
            max(10, min(600, rest_seconds)),
            token,
        ),
    )
    return cur.lastrowid


def uprav_sablonu(
    db: sqlite3.Connection,
    template_id: int,
    name: str,
    description: str,
    focus: str,
    rest_seconds: int,
) -> None:
    """Aktualizuje základní nastavení šablony včetně výchozí délky pauzy."""
    db.execute(
        """
        UPDATE workout_templates
        SET name = ?,
            description = ?,
            focus = ?,
            rest_seconds = ?
        WHERE id = ?
        """,
        (
            name.strip(),
            description.strip(),
            focus.strip() or "Custom",
            max(10, min(600, rest_seconds)),
            template_id,
        ),
    )


def pridej_cvik_do_sablony(
    db: sqlite3.Connection,
    template_id: int,
    exercise_id: int,
    target_sets: int = 3,
    target_reps: str = "8-12",
    target_weight_kg: float = 0.0,
) -> None:
    """Přidá cvik z katalogu na konec šablony."""
    max_order = db.execute(
        "SELECT COALESCE(MAX(order_index), 0) AS max_o FROM template_exercises WHERE template_id = ?",
        (template_id,),
    ).fetchone()["max_o"]

    db.execute(
        """
        INSERT INTO template_exercises (template_id, exercise_id, order_index, target_sets, target_reps, target_weight_kg)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            template_id,
            exercise_id,
            max_order + 1,
            max(1, min(20, target_sets)),
            target_reps.strip() or "8-12",
            max(0.0, target_weight_kg),
        ),
    )


def uprav_polozku_sablony(
    db: sqlite3.Connection,
    item_id: int,
    template_id: int,
    target_sets: int,
    target_reps: str,
    target_weight_kg: float,
) -> None:
    """Upraví cílový počet sérií, opakování a váhu u konkrétního cviku v šabloně."""
    db.execute(
        """
        UPDATE template_exercises
        SET target_sets = ?,
            target_reps = ?,
            target_weight_kg = ?
        WHERE id = ? AND template_id = ?
        """,
        (
            max(1, min(20, target_sets)),
            target_reps.strip() or "8-12",
            max(0.0, target_weight_kg),
            item_id,
            template_id,
        ),
    )


def odeber_polozku_sablony(db: sqlite3.Connection, item_id: int, template_id: int) -> None:
    """Odstraní cvik ze šablony a přepočítá pořadí zbývajících položek."""
    db.execute(
        "DELETE FROM template_exercises WHERE id = ? AND template_id = ?",
        (item_id, template_id),
    )
    zbyvajici = db.execute(
        "SELECT id FROM template_exercises WHERE template_id = ? ORDER BY order_index ASC, id ASC",
        (template_id,),
    ).fetchall()
    for index, polozka in enumerate(zbyvajici, start=1):
        db.execute(
            "UPDATE template_exercises SET order_index = ? WHERE id = ?",
            (index, polozka["id"]),
        )


def posun_polozku_sablony(db: sqlite3.Connection, item_id: int, template_id: int, smer: str) -> None:
    """Posune cvik v šabloně nahoru ('up') nebo dolů ('down')."""
    polozky = cviky_v_sablone(db, template_id)
    idx = next((i for i, p in enumerate(polozky) if p["id"] == item_id), None)
    if idx is None:
        return

    cil_idx = idx - 1 if smer == "up" else idx + 1
    if cil_idx < 0 or cil_idx >= len(polozky):
        return

    prvni = polozky[idx]
    druhy = polozky[cil_idx]

    db.execute(
        "UPDATE template_exercises SET order_index = ? WHERE id = ?",
        (druhy["order_index"], prvni["id"]),
    )
    db.execute(
        "UPDATE template_exercises SET order_index = ? WHERE id = ?",
        (prvni["order_index"], druhy["id"]),
    )


def zkopiruj_sablonu(db: sqlite3.Connection, zdrojova_id: int, cilovy_user_id: int) -> Optional[int]:
    """Zkopíruje systémovou (nebo sdílenou) šablonu i se všemi cviky do profilu uživatele."""
    zdroj = podle_id(db, zdrojova_id)
    if zdroj is None:
        return None

    novy_token = secrets.token_urlsafe(8)
    rest_sec = zdroj.get("rest_seconds") if zdroj.get("rest_seconds") else 90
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
            rest_sec,
            novy_token,
        ),
    )
    nova_id = cur.lastrowid

    cviky = cviky_v_sablone(db, zdrojova_id)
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
                c.get("target_weight_kg") or 0.0,
            ),
        )

    return nova_id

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

def najdi_podle_share_tokenu(db: sqlite3.Connection, share_token: str) -> Optional[dict]:
    """Najde šablonu podle sdílecího tokenu (pro veřejný náhled)."""
    return db.execute(
        """
        SELECT wt.*, u.username AS author_name
        FROM workout_templates wt
        LEFT JOIN users u ON u.id = wt.user_id
        WHERE wt.share_token = ?
        """,
        (share_token.strip(),),
    ).fetchone()


def doporucena_sablona_pro_frekvenci(db: sqlite3.Connection, pocet_dni: int) -> Optional[dict]:
    """Doporučí systémovou šablonu podle týdenní tréninkové frekvence (FR5)."""
    vsechny = systemove_sablony(db)
    if not vsechny:
        return None

    if pocet_dni <= 3:
        klicova_slova = ("full body", "základ", "začátečník")
    elif pocet_dni == 4:
        klicova_slova = ("upper", "horní")
    else:
        klicova_slova = ("push", "pull", "legs", "lower")

    for s in vsechny:
        text = f"{s.get('name') or ''} {s.get('focus') or ''}".lower()
        if any(k in text for k in klicova_slova):
            return s

    return vsechny[0]
