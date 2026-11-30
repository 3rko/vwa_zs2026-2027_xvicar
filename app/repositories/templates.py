import secrets
import sqlite3
from typing import Optional


def _vygeneruj_token() -> str:
    return secrets.token_urlsafe(8)


def uzivatelovy_sablony(db: sqlite3.Connection, user_id: int) -> list[dict]:
    """Vrátí vlastní tréninkové šablony daného uživatele."""
    return db.execute(
        """
        SELECT id, user_id, name, description, focus, rest_seconds, is_public, share_token, created_at
        FROM workout_templates
        WHERE user_id = ?
        ORDER BY id DESC
        """,
        (user_id,),
    ).fetchall()


def systemove_sablony(db: sqlite3.Connection) -> list[dict]:
    """Vrátí oficiální systémové šablony (user_id IS NULL)."""
    return db.execute(
        """
        SELECT id, user_id, name, description, focus, rest_seconds, is_public, share_token, created_at
        FROM workout_templates
        WHERE user_id IS NULL
        ORDER BY id ASC
        """,
    ).fetchall()


def podle_id(db: sqlite3.Connection, template_id: int) -> Optional[dict]:
    """Vrátí šablonu podle jejího ID."""
    return db.execute(
        """
        SELECT id, user_id, name, description, focus, rest_seconds, is_public, share_token, created_at
        FROM workout_templates
        WHERE id = ?
        """,
        (template_id,),
    ).fetchone()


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


def cviky_v_sablone(db: sqlite3.Connection, template_id: int) -> list[dict]:
    """Vrátí všechny cviky v šabloně v určeném pořadí."""
    return db.execute(
        """
        SELECT te.id, te.template_id, te.exercise_id, te.order_index,
               te.target_sets, te.target_reps, COALESCE(te.target_weight_kg, 0) AS target_weight_kg,
               e.name, e.muscle_group, e.equipment_type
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
    """Vytvoří novou šablonu pro uživatele a vrátí její ID."""
    cur = db.execute(
        """
        INSERT INTO workout_templates (user_id, name, description, focus, rest_seconds, is_public, share_token)
        VALUES (?, ?, ?, ?, ?, 1, ?)
        """,
        (
            user_id,
            name.strip(),
            description.strip(),
            focus.strip() or "Full Body",
            max(15, min(600, int(rest_seconds or 90))),
            _vygeneruj_token(),
        ),
    )
    return cur.lastrowid


def uprav_sablonu(
    db: sqlite3.Connection,
    template_id: int,
    name: str,
    description: str = "",
    focus: str = "Full Body",
    rest_seconds: int = 90,
) -> None:
    """Aktualizuje základní parametry šablony."""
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


def smaz_vlastni_sablonu(db: sqlite3.Connection, template_id: int, user_id: int) -> bool:
    """Smaže vlastní/zkopírovanou šablonu uživatele (nikdy systémovou šablonu)."""
    sablona = db.execute(
        "SELECT id FROM workout_templates WHERE id = ? AND user_id = ?",
        (template_id, user_id),
    ).fetchone()
    if not sablona:
        return False

    db.execute("DELETE FROM workout_templates WHERE id = ? AND user_id = ?", (template_id, user_id))
    return True


def zkopiruj_sablonu(db: sqlite3.Connection, template_id: int, target_user_id: int) -> Optional[int]:
    """Zkopíruje existující šablonu (včetně jejích cviků) do vlastních plánů uživatele."""
    zdroj = podle_id(db, template_id)
    if zdroj is None:
        return None

    cisty_nazev = zdroj["name"].replace(" (Kopie)", "").strip()
    novy_nazev = f"{cisty_nazev} (Kopie)"
    nova_id = vytvor_sablonu(
        db,
        user_id=target_user_id,
        name=novy_nazev,
        description=zdroj.get("description") or "",
        focus=zdroj.get("focus") or "Full Body",
        rest_seconds=int(zdroj.get("rest_seconds") or 90),
    )

    cviky = cviky_v_sablone(db, template_id)
    for poradi, c in enumerate(cviky, start=1):
        db.execute(
            """
            INSERT INTO template_exercises
                (template_id, exercise_id, order_index, target_sets, target_reps, target_weight_kg)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                nova_id,
                c["exercise_id"],
                poradi,
                c["target_sets"],
                c["target_reps"],
                c["target_weight_kg"],
            ),
        )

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
        "SELECT COALESCE(MAX(order_index), 0) AS max_o FROM template_exercises WHERE template_id = ?",
        (template_id,),
    ).fetchone()["max_o"]

    db.execute(
        """
        INSERT INTO template_exercises
            (template_id, exercise_id, order_index, target_sets, target_reps, target_weight_kg)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            template_id,
            exercise_id,
            max_order + 1,
            max(1, int(target_sets or 3)),
            str(target_reps).strip() or "8-12",
            max(0.0, float(target_weight_kg or 0.0)),
        ),
    )


def uprav_polozku_sablony(
    db: sqlite3.Connection,
    item_id: int,
    template_id: int,
    target_sets: int,
    target_reps: str,
    target_weight_kg: float = 0.0,
) -> None:
    """Upraví parametry jednoho cviku v šabloně."""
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
                max(1, int(target_sets or 3)),
                str(target_reps).strip() or "8-12",
                max(0.0, float(target_weight_kg or 0.0)),
                int(item_id),
                int(template_id),
            ),
        )


def posun_polozku_sablony(
    db: sqlite3.Connection,
    item_id: int,
    template_id: int,
    direction: str,
) -> None:
    """Posune položku v šabloně nahoru ('up') nebo dolů ('down') prohozením order_index."""
    polozky = cviky_v_sablone(db, template_id)
    idx = next((i for i, p in enumerate(polozky) if p["id"] == item_id), None)
    if idx is None:
        return

    soused_idx = idx - 1 if direction == "up" else idx + 1
    if soused_idx < 0 or soused_idx >= len(polozky):
        return

    prvni = polozky[idx]
    druhy = polozky[soused_idx]

    db.execute(
        "UPDATE template_exercises SET order_index = -1 WHERE id = ?",
        (prvni["id"],),
    )
    db.execute(
        "UPDATE template_exercises SET order_index = ? WHERE id = ?",
        (prvni["order_index"], druhy["id"]),
    )
    db.execute(
        "UPDATE template_exercises SET order_index = ? WHERE id = ?",
        (druhy["order_index"], prvni["id"]),
    )


def odeber_polozku_sablony(db: sqlite3.Connection, item_id: int, template_id: int) -> None:
    """Odstraní cvik ze šablony a přepočítá pořadí zbývajících cviků."""
    db.execute(
        "DELETE FROM template_exercises WHERE id = ? AND template_id = ?",
        (item_id, template_id),
    )
    zbyvajici = cviky_v_sablone(db, template_id)
    for poradi, p in enumerate(zbyvajici, start=1):
        db.execute(
            "UPDATE template_exercises SET order_index = ? WHERE id = ?",
            (poradi, p["id"]),
        )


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
