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


def _vypocitej_startovni_vahu(
    db: sqlite3.Connection,
    user_id: int,
    exercise_id: int,
    muscle_group: str,
    sablona_vaha: float,
    cilove_opakovani: int,
) -> float:
    """
    Určí předvyplněnou váhu pro cvik:
    - pokud existuje předchozí dokončený trénink se splněnými sériemi u tohoto cviku,
      vezme se minulá váha a pokud byly splněny všechny cílové opakování, váha se pozvolna zvedne;
    - jinak použije váhu ze šablony (nebo rozumný základ pro začátečníka).
    """
    posledni_serie = db.execute(
        """
        SELECT ws.weight_kg, ws.reps, wl.id AS log_id
        FROM workout_sets ws
        JOIN workout_logs wl ON wl.id = ws.workout_log_id
        WHERE wl.user_id = ?
          AND wl.status = 'completed'
          AND ws.exercise_id = ?
          AND ws.is_completed = 1
        ORDER BY wl.end_time DESC, ws.set_number ASC
        """,
        (user_id, exercise_id),
    ).fetchall()

    if posledni_serie:
        posledni_log_id = posledni_serie[0]["log_id"]
        serie_z_posledniho = [r for r in posledni_serie if r["log_id"] == posledni_log_id]
        minula_vaha = float(serie_z_posledniho[0]["weight_kg"] or 0.0)

        if minula_vaha > 0:
            # Progresivní navýšení, pokud uživatel v poslední sérii/sériích splnil cílový počet opakování
            splnilo_vse = all(int(s["reps"] or 0) >= cilove_opakovani for s in serie_z_posledniho)
            if splnilo_vse:
                krok = 5.0 if muscle_group == "Legs" else 2.5
                return round(minula_vaha + krok, 1)
            return round(minula_vaha, 1)

    return round(float(sablona_vaha or 0.0), 1)


def zaloz_trenink_ze_sablony(
    db: sqlite3.Connection,
    user_id: int,
    template_id: Optional[int] = None,
) -> int:
    """Vytvoří nový rozpracovaný trénink a předvyplní série včetně váhy a opakování."""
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
            cil_op = _cilovy_pocet_opakovani(c.get("target_reps") or "8-12")
            vaha = _vypocitej_startovni_vahu(
                db=db,
                user_id=user_id,
                exercise_id=c["exercise_id"],
                muscle_group=c.get("muscle_group") or "",
                sablona_vaha=float(c.get("target_weight_kg") or 0.0),
                cilove_opakovani=cil_op,
            )
            for poradi in range(1, pocet_serii + 1):
                db.execute(
                    """
                    INSERT INTO workout_sets (workout_log_id, exercise_id, set_number, weight_kg, reps, is_completed)
                    VALUES (?, ?, ?, ?, ?, 0)
                    """,
                    (log_id, c["exercise_id"], poradi, vaha, cil_op),
                )

    return log_id


def detail_treninku(db: sqlite3.Connection, log_id: int, user_id: int) -> Optional[dict]:
    """Načte hlavičku tréninku včetně nastavené délky pauzy ze šablony."""
    return db.execute(
        """
        SELECT wl.*, wt.name AS template_name, COALESCE(wt.rest_seconds, 90) AS rest_seconds
        FROM workout_logs wl
        LEFT JOIN workout_templates wt ON wt.id = wl.template_id
        WHERE wl.id = ? AND wl.user_id = ?
        """,
        (log_id, user_id),
    ).fetchone()


def serie_v_treninku(db: sqlite3.Connection, log_id: int, user_id: int) -> list[dict]:
    """Vrátí všechny série v tréninku seskupené podle cviku v pořadí šablony."""
    radky = db.execute(
        """
        SELECT ws.id, ws.workout_log_id, ws.exercise_id, ws.set_number,
               ws.weight_kg, ws.reps, ws.is_completed,
               e.name AS exercise_name, e.muscle_group, e.is_weighted,
               COALESCE(e.description, '') AS exercise_description,
               COALESCE(te.order_index, 999) AS order_index,
               COALESCE(te.target_reps, '8-12') AS target_reps
        FROM workout_sets ws
        JOIN exercises e ON e.id = ws.exercise_id
        LEFT JOIN workout_logs wl ON wl.id = ws.workout_log_id
        LEFT JOIN template_exercises te
               ON te.template_id = wl.template_id AND te.exercise_id = ws.exercise_id
        WHERE ws.workout_log_id = ?
        ORDER BY order_index ASC, e.id ASC, ws.set_number ASC
        """,
        (log_id,),
    ).fetchall()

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
                "exercise_description": r["exercise_description"],
                "muscle_group": r["muscle_group"],
                "is_weighted": r["is_weighted"],
                "target_reps": r["target_reps"],
                "posledni_vykon": posledni,
                "serie": [],
            }
        seskupeno[ex_id]["serie"].append(r)

    return list(seskupeno.values())

    """Vrátí všechny série v tréninku seskupené podle cviku v pořadí šablony."""
    radky = db.execute(
        """
        SELECT ws.id, ws.workout_log_id, ws.exercise_id, ws.set_number,
               ws.weight_kg, ws.reps, ws.is_completed,
               e.name AS exercise_name, e.muscle_group, e.is_weighted,
               COALESCE(te.order_index, 999) AS order_index,
               COALESCE(te.target_reps, '8-12') AS target_reps
        FROM workout_sets ws
        JOIN exercises e ON e.id = ws.exercise_id
        LEFT JOIN workout_logs wl ON wl.id = ws.workout_log_id
        LEFT JOIN template_exercises te
               ON te.template_id = wl.template_id AND te.exercise_id = ws.exercise_id
        WHERE ws.workout_log_id = ?
        ORDER BY order_index ASC, e.id ASC, ws.set_number ASC
        """,
        (log_id,),
    ).fetchall()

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
                "target_reps": r["target_reps"],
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
    return True


def pridej_serii_ke_cviku(db: sqlite3.Connection, log_id: int, exercise_id: int, user_id: int) -> None:
    """Přidá novou sérii a předvyplní u ní váhu a opakování podle poslední série daného cviku."""
    trenink = detail_treninku(db, log_id, user_id)
    if not trenink:
        return

    posledni = db.execute(
        """
        SELECT set_number, weight_kg, reps
        FROM workout_sets
        WHERE workout_log_id = ? AND exercise_id = ?
        ORDER BY set_number DESC
        LIMIT 1
        """,
        (log_id, exercise_id),
    ).fetchone()

    nove_cislo = (posledni["set_number"] + 1) if posledni else 1
    vychozi_vaha = float(posledni["weight_kg"]) if posledni else 0.0
    vychozi_op = int(posledni["reps"]) if posledni else 10

    db.execute(
        """
        INSERT INTO workout_sets (workout_log_id, exercise_id, set_number, weight_kg, reps, is_completed)
        VALUES (?, ?, ?, ?, ?, 0)
        """,
        (log_id, exercise_id, nove_cislo, vychozi_vaha, vychozi_op),
    )


def dokonci_trenink(db: sqlite3.Connection, log_id: int, user_id: int, note: str = "") -> Optional[dict]:
    """Spočítá celkovou tonáž ze splněných sérií, uzavře trénink a přičte +1 denní streak."""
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

    nyni_dt = datetime.now(timezone.utc)
    nyni_str = nyni_dt.strftime("%Y-%m-%d %H:%M:%S")
    dnes_datum = nyni_dt.strftime("%Y-%m-%d")

    db.execute(
        """
        UPDATE workout_logs
        SET status = 'completed',
            end_time = ?,
            total_tonnage_kg = ?,
            note = ?
        WHERE id = ? AND user_id = ?
        """,
        (nyni_str, celkova_tonaz, note.strip(), log_id, user_id),
    )

    uzivatel = db.execute(
        "SELECT current_streak, last_streak_date FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()

    # Přičteme +1 za každý odcvičený den (maximálně jednou za den)
    if uzivatel and uzivatel.get("last_streak_date") != dnes_datum:
        novy_streak = int(uzivatel.get("current_streak") or 0) + 1
        db.execute(
            "UPDATE users SET current_streak = ?, last_streak_date = ? WHERE id = ?",
            (novy_streak, dnes_datum, user_id),
        )

    return detail_treninku(db, log_id, user_id)

def historie_treninku(db: sqlite3.Connection, user_id: int) -> list[dict]:
    """Vrátí dokončené tréninky uživatele seřazené od nejnovějšího."""
    return db.execute(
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
