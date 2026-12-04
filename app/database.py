from collections.abc import Iterator
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "repify.db"

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    height_cm REAL,
    weight_kg REAL,
    gender TEXT,
    goal TEXT,
    workout_days TEXT DEFAULT 'Mon,Wed,Fri',
    current_streak INTEGER NOT NULL DEFAULT 0,
    last_streak_date TEXT,
    friend_code TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS roles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS user_roles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role_id INTEGER NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
    valid_from TEXT NOT NULL DEFAULT (datetime('now')),
    valid_to TEXT,
    UNIQUE(user_id, role_id, valid_from)
);

CREATE TABLE IF NOT EXISTS friendships (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    friend_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(user_id, friend_id),
    CHECK (user_id != friend_id)
);

CREATE TABLE IF NOT EXISTS exercises (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    muscle_group TEXT NOT NULL,
    description TEXT,
    is_weighted INTEGER NOT NULL DEFAULT 1,
    equipment_type TEXT NOT NULL DEFAULT 'barbell',
    is_global INTEGER NOT NULL DEFAULT 1,
    created_by_user_id INTEGER REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS workout_templates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    description TEXT,
    focus TEXT,
    rest_seconds INTEGER NOT NULL DEFAULT 90,
    is_public INTEGER NOT NULL DEFAULT 0,
    share_token TEXT UNIQUE,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS template_exercises (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    template_id INTEGER NOT NULL REFERENCES workout_templates(id) ON DELETE CASCADE,
    exercise_id INTEGER NOT NULL REFERENCES exercises(id) ON DELETE RESTRICT,
    order_index INTEGER NOT NULL,
    target_sets INTEGER NOT NULL DEFAULT 3,
    target_reps TEXT NOT NULL DEFAULT '8-12',
    target_weight_kg REAL DEFAULT 0,
    UNIQUE(template_id, order_index)
);

CREATE TABLE IF NOT EXISTS workout_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    template_id INTEGER REFERENCES workout_templates(id) ON DELETE SET NULL,
    start_time TEXT NOT NULL DEFAULT (datetime('now')),
    end_time TEXT,
    total_tonnage_kg REAL NOT NULL DEFAULT 0,
    note TEXT,
    status TEXT NOT NULL DEFAULT 'in_progress'
);

CREATE TABLE IF NOT EXISTS workout_sets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    workout_log_id INTEGER NOT NULL REFERENCES workout_logs(id) ON DELETE CASCADE,
    exercise_id INTEGER NOT NULL REFERENCES exercises(id) ON DELETE RESTRICT,
    set_number INTEGER NOT NULL,
    weight_kg REAL NOT NULL DEFAULT 0,
    reps INTEGER NOT NULL DEFAULT 0,
    is_completed INTEGER NOT NULL DEFAULT 0,
    UNIQUE(workout_log_id, exercise_id, set_number)
);
"""


def _dict_factory(cursor: sqlite3.Cursor, row: tuple) -> dict:
    return {col[0]: row[idx] for idx, col in enumerate(cursor.description)}


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = _dict_factory
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def get_db() -> Iterator[sqlite3.Connection]:
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Vytvoří tabulky, provede bezpečné migrace a naplní číselníky a ukázkové šablony."""
    with get_connection() as conn:
        conn.executescript(SCHEMA_SQL)

        columns = [
            row["name"]
            for row in conn.execute("PRAGMA table_info(exercises)").fetchall()
        ]
        if "equipment_type" not in columns:
            conn.execute(
                "ALTER TABLE exercises ADD COLUMN equipment_type TEXT NOT NULL DEFAULT 'barbell'"
            )
        if "is_global" not in columns:
            conn.execute(
                "ALTER TABLE exercises ADD COLUMN is_global INTEGER NOT NULL DEFAULT 1"
            )
        if "created_by_user_id" not in columns:
            conn.execute(
                "ALTER TABLE exercises ADD COLUMN created_by_user_id INTEGER REFERENCES users(id) ON DELETE CASCADE"
            )

        conn.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_exercises_global_name
            ON exercises(LOWER(name))
            WHERE is_global = 1
            """
        )

        conn.executemany(
            "INSERT OR IGNORE INTO roles (code, name) VALUES (?, ?)",
            [
                ("athlete", "Sportovec"),
                ("admin", "Administrátor"),
            ],
        )

        cviky = [
            ("Barbell Bench Press", "Chest", "Tlak s velkou činkou vleže na rovné lavici.", 1, "barbell", 1),
            ("Incline Dumbbell Press", "Chest", "Tlaky s jednoručkami na šikmé lavici.", 1, "dumbbell", 1),
            ("Barbell Back Squat", "Legs", "Dřep s velkou činkou na zádech.", 1, "barbell", 1),
            ("Romanian Deadlift", "Legs", "Rumunský mrtvý tah pro zadní stranu stehen.", 1, "barbell", 1),
            ("Leg Press", "Legs", "Tlaky nohama na leg pressu v plném rozsahu pohybu.", 1, "dumbbell", 1),
            ("Bulgarian Split Squat", "Legs", "Bulharský dřep s jednoručkami pro stabilitu a kvadricepsy.", 1, "dumbbell", 1),
            ("Lat Pulldown", "Back", "Stahování horní kladky na záda.", 1, "dumbbell", 1),
            ("Barbell Bent-Over Row", "Back", "Přítahy velké činky v předklonu.", 1, "barbell", 1),
            ("Pull-Ups", "Back", "Shyby nadhmatem s kontrolovaným spouštěním.", 0, "bodyweight", 1),
            ("Overhead Barbell Press", "Shoulders", "Tlaky s velkou činkou nad hlavu ve stoje.", 1, "barbell", 1),
            ("Dumbbell Lateral Raise", "Shoulders", "Upažování s jednoručkami pro střední část ramen.", 1, "dumbbell", 1),
            ("Tricep Cable Pushdown", "Arms", "Stahování horní kladky na triceps s lokty u těla.", 1, "dumbbell", 1),
            ("Barbell Bicep Curl", "Arms", "Bicepsový zdvih s velkou činkou ve stoje.", 1, "barbell", 1),
            ("Plank", "Core", "Výdrž na předloktí s pevným středem těla.", 0, "bodyweight", 1),
            ("Hanging Leg Raises", "Core", "Přednožování ve visu pro spodní část břišních svalů.", 0, "bodyweight", 1),
        ]
        for name, muscle_group, description, is_weighted, equipment_type, is_global in cviky:
            existujici = conn.execute(
                "SELECT id FROM exercises WHERE LOWER(name) = LOWER(?) AND is_global = 1",
                (name,),
            ).fetchone()
            if not existujici:
                conn.execute(
                    """
                    INSERT INTO exercises (name, muscle_group, description, is_weighted, equipment_type, is_global, created_by_user_id)
                    VALUES (?, ?, ?, ?, ?, ?, NULL)
                    """,
                    (name, muscle_group, description, is_weighted, equipment_type, is_global),
                )

        conn.execute(
            """
            DELETE FROM workout_templates
            WHERE user_id IS NULL
              AND (share_token IS NULL OR share_token = '')
              AND name IN (
                  'Full Body 3x (Začátečník / Základ)',
                  'Push / Pull / Legs – Push',
                  'Push / Pull / Legs – Pull',
                  'Lower Body & Core (Nohy a střed těla)',
                  'Upper Body (Horní polovina těla)'
              )
            """
        )

        sablony = [
            ("Full Body 3x (Začátečník / Základ)", "Komplexní trénink celého těla 3x týdně.", "Full Body", 90, 1, "SYS-FB-3X"),
            ("Push / Pull / Legs – Push", "Tlaky na hrudník, ramena a triceps.", "Push", 90, 1, "SYS-PPL-PUSH"),
            ("Push / Pull / Legs – Pull", "Tahové cviky na záda, zadní delty a biceps.", "Pull", 90, 1, "SYS-PPL-PULL"),
            ("Lower Body & Core (Nohy a střed těla)", "Silový trénink dolní poloviny těla a břicha.", "Legs", 120, 1, "SYS-LEGS-CORE"),
            ("Upper Body (Horní polovina těla)", "Vyvážený rozpis pro prsa, záda, ramena i paže.", "Upper Body", 90, 1, "SYS-UPPER-BODY"),
        ]
        for name, desc, focus, rest, is_pub, token in sablony:
            conn.execute(
                """
                INSERT OR IGNORE INTO workout_templates
                    (user_id, name, description, focus, rest_seconds, is_public, share_token)
                VALUES (NULL, ?, ?, ?, ?, ?, ?)
                """,
                (name, desc, focus, rest, is_pub, token),
            )

        def tpl_id(token: str) -> int:
            return conn.execute(
                "SELECT id FROM workout_templates WHERE share_token = ?", (token,)
            ).fetchone()["id"]

        def ex_id(nazev: str) -> int:
            return conn.execute(
                "SELECT id FROM exercises WHERE LOWER(name) = LOWER(?) AND is_global = 1", (nazev,)
            ).fetchone()["id"]

        polozky = [
            (tpl_id("SYS-FB-3X"), ex_id("Barbell Bench Press"), 1, 3, "8-10", 40.0),
            (tpl_id("SYS-FB-3X"), ex_id("Barbell Back Squat"), 2, 3, "8-10", 50.0),
            (tpl_id("SYS-FB-3X"), ex_id("Barbell Bent-Over Row"), 3, 3, "8-12", 40.0),
            (tpl_id("SYS-FB-3X"), ex_id("Overhead Barbell Press"), 4, 3, "8-12", 30.0),

            (tpl_id("SYS-PPL-PUSH"), ex_id("Barbell Bench Press"), 1, 4, "6-10", 50.0),
            (tpl_id("SYS-PPL-PUSH"), ex_id("Incline Dumbbell Press"), 2, 3, "8-12", 20.0),
            (tpl_id("SYS-PPL-PUSH"), ex_id("Overhead Barbell Press"), 3, 3, "8-10", 35.0),
            (tpl_id("SYS-PPL-PUSH"), ex_id("Dumbbell Lateral Raise"), 4, 4, "12-15", 10.0),
            (tpl_id("SYS-PPL-PUSH"), ex_id("Tricep Cable Pushdown"), 5, 3, "10-12", 25.0),

            (tpl_id("SYS-PPL-PULL"), ex_id("Barbell Bent-Over Row"), 1, 4, "8-10", 45.0),
            (tpl_id("SYS-PPL-PULL"), ex_id("Lat Pulldown"), 2, 3, "8-12", 45.0),
            (tpl_id("SYS-PPL-PULL"), ex_id("Pull-Ups"), 3, 3, "6-10", 0.0),
            (tpl_id("SYS-PPL-PULL"), ex_id("Barbell Bicep Curl"), 4, 3, "10-12", 25.0),

            (tpl_id("SYS-LEGS-CORE"), ex_id("Barbell Back Squat"), 1, 4, "6-10", 60.0),
            (tpl_id("SYS-LEGS-CORE"), ex_id("Romanian Deadlift"), 2, 3, "8-10", 60.0),
            (tpl_id("SYS-LEGS-CORE"), ex_id("Leg Press"), 3, 3, "10-12", 100.0),
            (tpl_id("SYS-LEGS-CORE"), ex_id("Hanging Leg Raises"), 4, 3, "10-15", 0.0),

            (tpl_id("SYS-UPPER-BODY"), ex_id("Barbell Bench Press"), 1, 3, "8-10", 45.0),
            (tpl_id("SYS-UPPER-BODY"), ex_id("Lat Pulldown"), 2, 3, "8-12", 45.0),
            (tpl_id("SYS-UPPER-BODY"), ex_id("Overhead Barbell Press"), 3, 3, "8-10", 30.0),
            (tpl_id("SYS-UPPER-BODY"), ex_id("Dumbbell Lateral Raise"), 4, 3, "12-15", 10.0),
            (tpl_id("SYS-UPPER-BODY"), ex_id("Barbell Bicep Curl"), 5, 2, "10-12", 25.0),
            (tpl_id("SYS-UPPER-BODY"), ex_id("Tricep Cable Pushdown"), 6, 2, "10-12", 25.0),
        ]
        conn.executemany(
            """
            INSERT OR IGNORE INTO template_exercises
                (template_id, exercise_id, order_index, target_sets, target_reps, target_weight_kg)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            polozky,
        )

        for t_id, ex_ident, _, _, _, vaha in polozky:
            if vaha > 0:
                conn.execute(
                    """
                    UPDATE template_exercises
                    SET target_weight_kg = ?
                    WHERE template_id = ? AND exercise_id = ? AND COALESCE(target_weight_kg, 0) = 0
                    """,
                    (vaha, t_id, ex_ident),
                )

        conn.commit()
