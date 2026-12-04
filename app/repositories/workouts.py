import re
import sqlite3
from datetime import datetime, timezone
from typing import Optional
from app.repositories import templates as tpl_repo


def _cilovy_pocet_opakovani(target_reps: str) -> int:
    """Převede řetězec jako '8-12' nebo '10' na cílové číslo opakování (horní hranici)."""
    if not target_reps:
        return 10
    cisla = [int(x) for x in re.findall(r"\d+", str(target_reps))]
    if not cisla:
        return 10
    return max(1, max(cisla))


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
    log_id = int(cur.lastrowid)

    if template_id is not None:
        cviky = tpl_repo.cviky_v_sablone(db, template_id)
        for c in cviky:
            pocet_serii = max(1, int(c["target_sets"] or 3))
            vychozi_vaha = float(c["target_weight_kg"] or 0.0) if "target_weight_kg" in c.keys() else 0.0
            cil_op = _cilovy_pocet_opakovani(c["target_reps"] or "8-12")
            for poradi in range(1, pocet_serii + 1):
                db.execute(
                    """
                    INSERT INTO workout_sets (workout_log_id, exercise_id, set_number, weight_kg, reps, is_completed)
                    VALUES (?, ?, ?, ?, ?, 0)
                    """,
                    (log_id, c["exercise_id"], poradi, vychozi_vaha, cil_op),
                )

    db.commit()
    return log_id


def detail_treninku(db: sqlite3.Connection, log_id: int, user_id: int) -> Optional[dict]:
    """Načte hlavičku tréninku a ověří, že patří danému uživateli."""
    row = db.execute(
        """
        SELECT wl.*, wt.name AS template_name, COALESCE(wt.rest_seconds, 90) AS rest_seconds
        FROM workout_logs wl
        LEFT JOIN workout_templates wt ON wt.id = wl.template_id
        WHERE wl.id = ? AND wl.user_id = ?
        """,
        (log_id, user_id),
    ).fetchone()
    return dict(row) if row is not None else None


def serie_v_treninku(db: sqlite3.Connection, log_id: int, user_id: int) -> list[dict]:
    """Vrátí všechny série v tréninku seskupené podle cviku v pořadí šablony."""
    radky = db.execute(
        """
        SELECT ws.id, ws.workout_log_id, ws.exercise_id, ws.set_number,
               ws.weight_kg, ws.reps, ws.is_completed,
               e.name AS exercise_name, e.muscle_group, e.is_weighted,
               COALESCE(e.equipment_type, 'barbell') AS equipment_type,
               COALESCE(e.description, '') AS exercise_description,
               COALESCE(te.order_index, 999) AS order_index,
               COALESCE(te.target_reps, '8-12') AS target_reps
        FROM workout_sets ws
        JOIN exercises e ON e.id = ws.exercise_id
        LEFT JOIN workout_logs wl ON wl.id = ws.workout_log_id
        LEFT JOIN template_exercises te
               ON te.template_id = wl.template_id AND te.exercise_id = ws.exercise_id
        WHERE ws.workout_log_id = ?
        ORDER BY ws.id ASC, ws.set_number ASC
        """,
        (log_id,),
    ).fetchall()

    seskupeno: dict[int, dict] = {}
    for r in radky:
        ex_id = r["exercise_id"]
        if ex_id not in seskupeno:
            posledni = db.execute(
                """
                SELECT ws.weight_kg, ws.reps, wl.end_time
                FROM workout_sets ws
                JOIN workout_logs wl ON wl.id = ws.workout_log_id
                WHERE wl.user_id = ?
                  AND wl.status = 'completed'
                  AND wl.id != ?
                  AND ws.exercise_id = ?
                  AND ws.is_completed = 1
                ORDER BY wl.end_time DESC, ws.set_number DESC
                LIMIT 1
                """,
                (user_id, log_id, ex_id),
            ).fetchone()

            seskupeno[ex_id] = {
                "exercise_id": ex_id,
                "exercise_name": r["exercise_name"],
                "exercise_description": r["exercise_description"],
                "muscle_group": r["muscle_group"],
                "is_weighted": r["is_weighted"],
                "equipment_type": r["equipment_type"],
                "target_reps": r["target_reps"],
                "posledni_vykon": dict(posledni) if posledni is not None else None,
                "serie": [],
            }
        seskupeno[ex_id]["serie"].append(dict(r))

    return list(seskupeno.values())


def synchronizuj_trenink_se_sablonou(db: sqlite3.Connection, log_id: int, user_id: int) -> None:
    """Sladí rozcvičený trénink s aktuální šablonou při zachování už splněných sérií."""
    trenink = detail_treninku(db, log_id, user_id)
    if trenink is None or trenink["status"] == "completed":
        return

    template_id = trenink["template_id"]
    if not template_id:
        return

    polozky_sablony = db.execute(
        """
        SELECT exercise_id, order_index, target_sets, target_reps
        FROM template_exercises
        WHERE template_id = ?
        ORDER BY order_index ASC, id ASC
        """,
        (template_id,),
    ).fetchall()

    sablona_ids = [p["exercise_id"] for p in polozky_sablony]

    if sablona_ids:
        placeholders = ",".join("?" for _ in sablona_ids)
        db.execute(
            f"""
            DELETE FROM workout_sets
            WHERE workout_log_id = ?
              AND is_completed = 0
              AND exercise_id NOT IN ({placeholders})
            """,
            (log_id, *sablona_ids),
        )
    else:
        db.execute(
            "DELETE FROM workout_sets WHERE workout_log_id = ? AND is_completed = 0",
            (log_id,),
        )

    for p in polozky_sablony:
        ex_id = p["exercise_id"]
        cil_setu = max(1, int(p["target_sets"] or 1))
        cil_opakovani = _cilovy_pocet_opakovani(p["target_reps"] or "8-12")

        existujici_serie = db.execute(
            """
            SELECT id, is_completed, set_number, weight_kg
            FROM workout_sets
            WHERE workout_log_id = ? AND exercise_id = ?
            ORDER BY set_number ASC, id ASC
            """,
            (log_id, ex_id),
        ).fetchall()

        hotove_pocet = sum(1 for s in existujici_serie if s["is_completed"])
        nesplnene = [s for s in existujici_serie if not s["is_completed"]]
        pozadovane_nesplnene = max(0, cil_setu - hotove_pocet)
        vychozi_vaha = float(nesplnene[0]["weight_kg"] or 0.0) if nesplnene else 0.0

        for s in nesplnene[:pozadovane_nesplnene]:
            db.execute(
                """
                UPDATE workout_sets
                SET reps = ?
                WHERE id = ? AND workout_log_id = ?
                """,
                (cil_opakovani, s["id"], log_id),
            )

        for s in nesplnene[pozadovane_nesplnene:]:
            db.execute(
                "DELETE FROM workout_sets WHERE id = ? AND workout_log_id = ?",
                (s["id"], log_id),
            )

        aktualni_pocet = hotove_pocet + min(len(nesplnene), pozadovane_nesplnene)
        for set_num in range(aktualni_pocet + 1, cil_setu + 1):
            db.execute(
                """
                INSERT INTO workout_sets (workout_log_id, exercise_id, set_number, weight_kg, reps, is_completed)
                VALUES (?, ?, ?, ?, ?, 0)
                """,
                (log_id, ex_id, set_num, vychozi_vaha, cil_opakovani),
            )

    db.commit()


def uloz_serii(
    db: sqlite3.Connection,
    set_id: int,
    user_id: int,
    weight_kg: float,
    reps: int,
    is_completed: int,
) -> bool:
    """Uloží váhu, počet opakování a stav splnění série."""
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
    db.commit()
    return True


def pridej_serii_ke_cviku(db: sqlite3.Connection, log_id: int, exercise_id: int, user_id: int) -> None:
    """Přidá na konec daného cviku v běžícím tréninku novou sérii."""
    trenink = detail_treninku(db, log_id, user_id)
    if not trenink:
        return

    posledni_set = db.execute(
        """
        SELECT set_number, weight_kg, reps
        FROM workout_sets
        WHERE workout_log_id = ? AND exercise_id = ?
        ORDER BY set_number DESC
        LIMIT 1
        """,
        (log_id, exercise_id),
    ).fetchone()

    nove_cislo = (posledni_set["set_number"] if posledni_set else 0) + 1
    vychozi_vaha = float(posledni_set["weight_kg"] or 0.0) if posledni_set else 0.0
    vychozi_op = int(posledni_set["reps"] or 10) if posledni_set else 10

    db.execute(
        """
        INSERT INTO workout_sets (workout_log_id, exercise_id, set_number, weight_kg, reps, is_completed)
        VALUES (?, ?, ?, ?, ?, 0)
        """,
        (log_id, exercise_id, nove_cislo, vychozi_vaha, vychozi_op),
    )
    db.commit()


def pridej_cvik_do_treninku(
    db: sqlite3.Connection,
    log_id: int,
    exercise_id: int,
    user_id: int,
    sets_count: int = 3,
    reps: int = 10,
    weight_kg: float = 0.0,
) -> None:
    """Přidá do běžícího tréninku neplánovaný cvik z katalogu."""
    trenink = detail_treninku(db, log_id, user_id)
    if not trenink:
        return

    cvik = db.execute("SELECT id FROM exercises WHERE id = ?", (exercise_id,)).fetchone()
    if not cvik:
        return

    posledni_vykon = db.execute(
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
        (user_id, exercise_id),
    ).fetchone()

    vaha = float(weight_kg) if weight_kg else (float(posledni_vykon["weight_kg"] or 0.0) if posledni_vykon else 0.0)
    opakovani = int(reps) if reps else (int(posledni_vykon["reps"] or 10) if posledni_vykon else 10)
    pocet = max(1, min(int(sets_count or 3), 10))

    for cislo in range(1, pocet + 1):
        db.execute(
            """
            INSERT INTO workout_sets (workout_log_id, exercise_id, set_number, weight_kg, reps, is_completed)
            VALUES (?, ?, ?, ?, ?, 0)
            """,
            (log_id, exercise_id, cislo, vaha, opakovani),
        )
    db.commit()


def dokonci_trenink(db: sqlite3.Connection, log_id: int, user_id: int, note: str = "") -> Optional[dict]:
    """Spočítá celkovou tonáž ze splněných sérií, uzavře trénink a aktualizuje streak."""
    trenink = detail_treninku(db, log_id, user_id)
    if not trenink:
        return None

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
    dnes_datum = datetime.now(timezone.utc).strftime("%Y-%m-%d")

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

    uzivatel = db.execute(
        "SELECT current_streak, last_streak_date FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    posledni_datum = uzivatel["last_streak_date"] if uzivatel and "last_streak_date" in uzivatel.keys() else None
    if uzivatel and posledni_datum != dnes_datum:
        db.execute(
            """
            UPDATE users
            SET current_streak = current_streak + 1,
                last_streak_date = ?
            WHERE id = ?
            """,
            (dnes_datum, user_id),
        )

    db.commit()
    return detail_treninku(db, log_id, user_id)


def historie_treninku(db: sqlite3.Connection, user_id: int) -> list[dict]:
    """Vrátí dokončené tréninky uživatele seřazené od nejnovějšího."""
    rows = db.execute(
        """
        SELECT wl.id, wl.template_id, wl.start_time, wl.end_time,
               wl.total_tonnage_kg, wl.note, wl.status,
               wt.name AS template_name,
               COUNT(ws.id) AS total_sets
        FROM workout_logs wl
        LEFT JOIN workout_templates wt ON wt.id = wl.template_id
        LEFT JOIN workout_sets ws ON ws.workout_log_id = wl.id AND ws.is_completed = 1
        WHERE wl.user_id = ? AND wl.status = 'completed'
        GROUP BY wl.id
        ORDER BY wl.end_time DESC, wl.id DESC
        """,
        (user_id,),
    ).fetchall()
    return [dict(r) for r in rows]
