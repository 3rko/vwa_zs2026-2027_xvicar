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
    name TEXT NOT NULL UNIQUE,
    muscle_group TEXT NOT NULL,
    description TEXT,
    is_weighted INTEGER NOT NULL DEFAULT 1,
    equipment_type TEXT NOT NULL DEFAULT 'barbell'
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

        conn.executemany(
            "INSERT OR IGNORE INTO roles (code, name) VALUES (?, ?)",
            [
                ("athlete", "Sportovec"),
                ("admin", "Administrátor"),
            ],
        )

        cviky = [
            ("Barbell Bench Press", "Chest", "Tlak s velkou činkou vleže na rovné lavici.", 1, "barbell"),
            ("Incline Dumbbell Press", "Chest", "Tlaky s jednoručkami na šikmé lavici.", 1, "dumbbell"),
            ("Barbell Back Squat", "Legs", "Dřep s velkou činkou na zádech.", 1, "barbell"),
            ("Romanian Deadlift", "Legs", "Rumunský mrtvý tah pro zadní stranu stehen.", 1, "barbell"),
            ("Lat Pulldown", "Back", "Stahování horní kladky na záda.", 1, "dumbbell"),
            ("Barbell Bent-Over Row", "Back", "Přítahy velké činky v předklonu.", 1, "barbell"),
            ("Overhead Barbell Press", "Shoulders", "Tlaky s velkou činkou nad hlavu ve stoje.", 1, "barbell"),
            ("Dumbbell Lateral Raise", "Shoulders", "Upažování s jednoručkami pro střední část ramen.", 1, "dumbbell"),
            ("Plank", "Core", "Výdrž na předloktí s pevným středem těla.", 0, "bodyweight"),
        ]
        conn.executemany(
            """
            INSERT OR IGNORE INTO exercises (name, muscle_group, description, is_weighted, equipment_type)
            VALUES (?, ?, ?, ?, ?)
            """,
            cviky,
        )

        existujici_sablony = conn.execute(
            "SELECT id, name FROM workout_templates WHERE user_id IS NULL"
        ).fetchall()
        if not existujici_sablony:
            sablony = [
                ("Full Body 3x (Začátečník / Základ)", "Komplexní trénink celého těla 3x týdně.", "Full Body", 90, 1, "SYS-FB-3X"),
                ("Push / Pull / Legs – Push", "Tlaky na hrudník, ramena a triceps.", "Push", 90, 1, "SYS-PPL-PUSH"),
                ("Push / Pull / Legs – Pull", "Tahové cviky na záda a biceps.", "Pull", 90, 1, "SYS-PPL-PULL"),
            ]
            for name, desc, focus, rest, is_pub, token in sablony:
                conn.execute(
                    """
                    INSERT INTO workout_templates (user_id, name, description, focus, rest_seconds, is_public, share_token)
                    VALUES (NULL, ?, ?, ?, ?, ?, ?)
                    """,
                    (name, desc, focus, rest, is_pub, token),
                )

            id_fb = conn.execute(
                "SELECT id FROM workout_templates WHERE share_token = 'SYS-FB-3X'"
            ).fetchone()["id"]
            id_push = conn.execute(
                "SELECT id FROM workout_templates WHERE share_token = 'SYS-PPL-PUSH'"
            ).fetchone()["id"]
            id_pull = conn.execute(
                "SELECT id FROM workout_templates WHERE share_token = 'SYS-PPL-PULL'"
            ).fetchone()["id"]

            def ex_id(nazev: str) -> int:
                return conn.execute("SELECT id FROM exercises WHERE name = ?", (nazev,)).fetchone()["id"]

            polozky = [
                (id_fb, ex_id("Barbell Bench Press"), 1, 3, "8-10", 40.0),
                (id_fb, ex_id("Barbell Back Squat"), 2, 3, "8-10", 50.0),
                (id_fb, ex_id("Barbell Bent-Over Row"), 3, 3, "8-12", 40.0),
                (id_fb, ex_id("Overhead Barbell Press"), 4, 3, "8-12", 30.0),

                (id_push, ex_id("Barbell Bench Press"), 1, 4, "6-10", 50.0),
                (id_push, ex_id("Incline Dumbbell Press"), 2, 3, "8-12", 20.0),
                (id_push, ex_id("Overhead Barbell Press"), 3, 3, "8-10", 35.0),
                (id_push, ex_id("Dumbbell Lateral Raise"), 4, 4, "12-15", 10.0),

                (id_pull, ex_id("Barbell Bent-Over Row"), 1, 4, "8-10", 45.0),
                (id_pull, ex_id("Lat Pulldown"), 2, 3, "8-12", 45.0),
                (id_pull, ex_id("Romanian Deadlift"), 3, 3, "8-10", 60.0),
            ]
            conn.executemany(
                """
                INSERT OR IGNORE INTO template_exercises
                    (template_id, exercise_id, order_index, target_sets, target_reps, target_weight_kg)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                polozky,
            )

        conn.commit()
