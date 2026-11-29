import sqlite3
from datetime import datetime, timezone
from typing import Optional
from app.repositories import templates as tpl_repo


def zaloz_trenink_ze_sablony(
    db: sqlite3.Connection,
    user_id: int,
    template_id: Optional[int] = None,
) -> int:
    """Vytvoří nový rozpracovaný trénink (workout_logs) a předvyplní série ze šablony."""
    nyni = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    cur = db.execute(
        """
        INSERT INTO workout_logs (user_id, template_id, start_time, status)
        VALUES (?, ?, ?, 'in_progress')
        """,
        (user_id, template_id, nyni),
    )
    log_id = cur.lastrowid

    if template_id is not None:
        cviky = tpl_repo.cviky_v_sablone(db, template_id)
        for c in cviky:
            pocet_serii = max(1, int(c["target_sets"] or 3))
            for poradi in range(1, pocet_serii + 1):
                db.execute(
                    """
                    INSERT INTO workout_sets (workout_log_id, exercise_id, set_number, weight_kg, reps, is_completed)
                    VALUES (?, ?, ?, 0, 0, 0)
                    """,
                    (log_id, c["exercise_id"], poradi),
                )

    return log_id


def detail_treninku(db: sqlite3.Connection, log_id: int, user_id: int) -> Optional[dict]:
    """Načte hlavičku tréninku a ověří, že patří danému uživateli."""
    return db.execute(
        """
        SELECT wl.*, wt.name AS template_name
        FROM workout_logs wl
        LEFT JOIN workout_templates wt ON wt.id = wl.template_id
        WHERE wl.id = ? AND wl.user_id = ?
        """,
        (log_id, user_id),
    ).fetchone()


def serie_v_treninku(db: sqlite3.Connection, log_id: int, user_id: int) -> list[dict]:
    """Vrátí všechny série v tréninku seskupené podle cviku včetně posledního výkonu uživatele."""
    radky = db.execute(
        """
        SELECT ws.id, ws.workout_log_id, ws.exercise_id, ws.set_number,
               ws.weight_kg, ws.reps, ws.is_completed,
               e.name AS exercise_name, e.muscle_group, e.is_weighted
        FROM workout_sets ws
        JOIN exercises e ON e.id = ws.exercise_id
        WHERE ws.workout_log_id = ?
        ORDER BY e.id, ws.set_number
        """,
        (log_id,),
    ).fetchall()

    # Seskupíme série podle exercise_id a doplníme poslední splněný výkon u každého cviku
    seskupeno: dict[int, dict] = {}
    for r in radky:
        ex_id = r["exercise_id"]
        if ex_id not in seskupeno:
            posledni = db.execute(
                """
                SELECT ws.weight_kg, ws.reps
                FROM workout_sets ws
                JOIN workout_logs wl ON wl.id = ws.workout_log_id
                WHERE wl.user_id = ?
                  AND wl.status = 'completed'
                  AND ws.exercise_id = ?
                  AND ws.is_completed = 1
                ORDER BY wl.end_time DESC, ws.set_number DESC
                LIMIT 1
                """,
                (user_id, ex_id),
            ).fetchone()

            seskupeno[ex_id] = {
                "exercise_id": ex_id,
                "exercise_name": r["exercise_name"],
                "muscle_group": r["muscle_group"],
                "is_weighted": r["is_weighted"],
                "posledni_vykon": posledni,
                "serie": [],
            }
        seskupeno[ex_id]["serie"].append(r)

    return list(seskupeno.values())


def uloz_serii(
    db: sqlite3.Connection,
    set_id: int,
    user_id: int,
    weight_kg: float,
    reps: int,
    is_completed: int,
) -> bool:
    """Uloží váhu, počet opakování a stav splnění série (s kontrolou vlastníka)."""
    existuje = db.execute(
        """
        SELECT ws.id
        FROM workout_sets ws
        JOIN workout_logs wl ON wl.id = ws.workout_log_id
        WHERE ws.id = ? AND wl.user_id = ?
        """,
        (set_id, user_id),
    ).fetchone()
    if not existuje:
        return False

    db.execute(
        """
        UPDATE workout_sets
        SET weight_kg = ?, reps = ?, is_completed = ?
        WHERE id = ?
        """,
        (max(0.0, weight_kg), max(0, reps), 1 if is_completed else 0, set_id),
    )
    return True


def pridej_serii_ke_cviku(db: sqlite3.Connection, log_id: int, exercise_id: int, user_id: int) -> None:
    """Přidá na konec daného cviku v běžícím tréninku novou sérii."""
    trenink = detail_treninku(db, log_id, user_id)
    if not trenink:
        return

    max_cislo = db.execute(
        "SELECT COALESCE(MAX(set_number), 0) AS max_s FROM workout_sets WHERE workout_log_id = ? AND exercise_id = ?",
        (log_id, exercise_id),
    ).fetchone()["max_s"]

    db.execute(
        """
        INSERT INTO workout_sets (workout_log_id, exercise_id, set_number, weight_kg, reps, is_completed)
        VALUES (?, ?, ?, 0, 0, 0)
        """,
        (log_id, exercise_id, max_cislo + 1),
    )


def dokonci_trenink(db: sqlite3.Connection, log_id: int, user_id: int, note: str = "") -> Optional[dict]:
    """Spočítá celkovou tonáž ze splněných sérií, uzavře trénink a přičte streak."""
    trenink = detail_treninku(db, log_id, user_id)
    if not trenink:
        return None

    # Tonáž = součet (weight_kg * reps) přes všechny splněné série daného tréninku
    tonaz_radek = db.execute(
        """
        SELECT COALESCE(SUM(weight_kg * reps), 0) AS tonaz
        FROM workout_sets
        WHERE workout_log_id = ? AND is_completed = 1
        """,
        (log_id,),
    ).fetchone()
    celkova_tonaz = round(float(tonaz_radek["tonaz"] or 0), 1)

    nyni = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    db.execute(
        """
        UPDATE workout_logs
        SET status = 'completed',
            end_time = ?,
            total_tonnage_kg = ?,
            note = ?
        WHERE id = ? AND user_id = ?
        """,
        (nyni, celkova_tonaz, note.strip(), log_id, user_id),
    )

    # Jednoduché navýšení streaku o 1 při dokončení tréninku
    db.execute(
        "UPDATE users SET current_streak = current_streak + 1 WHERE id = ?",
        (user_id,),
    )

    return detail_treninku(db, log_id, user_id)
