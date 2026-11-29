import sqlite3
from pathlib import Path
from typing import Iterator

DB_PATH = Path(__file__).resolve().parent.parent / "repify.db"


def dict_factory(cursor: sqlite3.Cursor, row: tuple) -> dict:
    """Převede řádek z databáze na slovník {sloupec: hodnota}."""
    nazvy = [col[0] for col in cursor.description]
    return dict(zip(nazvy, row))


def get_db() -> Iterator[sqlite3.Connection]:
    """Dependency pro FastAPI: otevře spojení, zajistí commit/rollback a zavře."""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = dict_factory
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _zajisti_sloupce(conn: sqlite3.Connection) -> None:
    """Bezpečně doplní nové sloupce, pokud databáze vznikla v předchozím kroku."""
    user_cols = {r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()}
    if "last_streak_date" not in user_cols:
        conn.execute("ALTER TABLE users ADD COLUMN last_streak_date TEXT")

    tpl_cols = {r["name"] for r in conn.execute("PRAGMA table_info(workout_templates)").fetchall()}
    if "rest_seconds" not in tpl_cols:
        conn.execute("ALTER TABLE workout_templates ADD COLUMN rest_seconds INTEGER NOT NULL DEFAULT 90")

    te_cols = {r["name"] for r in conn.execute("PRAGMA table_info(template_exercises)").fetchall()}
    if "target_weight_kg" not in te_cols:
        conn.execute("ALTER TABLE template_exercises ADD COLUMN target_weight_kg REAL NOT NULL DEFAULT 0")


def init_db() -> None:
    """Vytvoří tabulky, doplní nové sloupce a vloží výchozí data (seed)."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = dict_factory
    conn.execute("PRAGMA foreign_keys = ON")

    try:
        conn.executescript(
            """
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
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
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
                valid_from TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                valid_to TEXT
            );

            CREATE TABLE IF NOT EXISTS exercises (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                muscle_group TEXT NOT NULL,
                description TEXT,
                is_weighted INTEGER NOT NULL DEFAULT 1,
                is_global INTEGER NOT NULL DEFAULT 1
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
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS template_exercises (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                template_id INTEGER NOT NULL REFERENCES workout_templates(id) ON DELETE CASCADE,
                exercise_id INTEGER NOT NULL REFERENCES exercises(id) ON DELETE CASCADE,
                order_index INTEGER NOT NULL,
                target_sets INTEGER NOT NULL DEFAULT 3,
                target_reps TEXT NOT NULL DEFAULT '8-12',
                target_weight_kg REAL NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS workout_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                template_id INTEGER REFERENCES workout_templates(id) ON DELETE SET NULL,
                start_time TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                end_time TEXT,
                total_tonnage_kg REAL NOT NULL DEFAULT 0,
                note TEXT,
                status TEXT NOT NULL DEFAULT 'in_progress'
            );

            CREATE TABLE IF NOT EXISTS workout_sets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                workout_log_id INTEGER NOT NULL REFERENCES workout_logs(id) ON DELETE CASCADE,
                exercise_id INTEGER NOT NULL REFERENCES exercises(id) ON DELETE CASCADE,
                set_number INTEGER NOT NULL,
                weight_kg REAL NOT NULL DEFAULT 0,
                reps INTEGER NOT NULL DEFAULT 0,
                is_completed INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS friendships (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                friend_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """
        )

        _zajisti_sloupce(conn)

        conn.execute("INSERT OR IGNORE INTO roles (code, name) VALUES (?, ?)", ("athlete", "Sportovec"))
        conn.execute("INSERT OR IGNORE INTO roles (code, name) VALUES (?, ?)", ("admin", "Administrátor"))

        # Katalog cviků (pokud je prázdný)
        pocet_cviku = conn.execute("SELECT COUNT(*) AS cnt FROM exercises").fetchone()["cnt"]
        if pocet_cviku == 0:
            cviky = [
                ("Barbell Bench Press", "Chest", "Tlak s velkou činkou vleže na rovné lavici.", 1, 1),
                ("Incline Dumbbell Press", "Chest", "Tlak s jednoručkami na šikmé lavici hlavou nahoru.", 1, 1),
                ("Barbell Back Squat", "Legs", "Dřep s velkou činkou na zádech.", 1, 1),
                ("Romanian Deadlift", "Legs", "Rumunský mrtvý tah pro hamstringy a hýždě.", 1, 1),
                ("Conventional Deadlift", "Back", "Klasický mrtvý tah ze země.", 1, 1),
                ("Pull-Ups", "Back", "Shyby nadhmatem na hrazdě.", 0, 1),
                ("Barbell Bent-Over Row", "Back", "Přítahy velké činky v předklonu.", 1, 1),
                ("Overhead Barbell Press", "Shoulders", "Tlaky s velkou činkou vestoje nad hlavu.", 1, 1),
                ("Dumbbell Lateral Raises", "Shoulders", "Upažování s jednoručkami vestoje.", 1, 1),
                ("Barbell Bicep Curl", "Arms", "Bicepsový zdvih s velkou činkou vestoje.", 1, 1),
                ("Tricep Cable Pushdown", "Arms", "Stahování horní kladky na triceps.", 1, 1),
            ]
            conn.executemany(
                "INSERT INTO exercises (name, muscle_group, description, is_weighted, is_global) VALUES (?, ?, ?, ?, ?)",
                cviky,
            )

        # Oficiální systémové šablony se startovními váhami pro začátečníka
        pocet_sablon = conn.execute(
            "SELECT COUNT(*) AS cnt FROM workout_templates WHERE user_id IS NULL"
        ).fetchone()["cnt"]
        if pocet_sablon == 0:
            cur1 = conn.execute(
                """
                INSERT INTO workout_templates (user_id, name, description, focus, rest_seconds, is_public, share_token)
                VALUES (NULL, ?, ?, ?, 90, 1, ?)
                """,
                (
                    "Full Body 3x (Začátečník / Základ)",
                    "Komplexní trénink celého těla s výchozími váhami pro začátečníky.",
                    "Full Body",
                    "sys-fullbody-3x",
                ),
            )
            tpl1_id = cur1.lastrowid
            conn.executemany(
                """
                INSERT INTO template_exercises (template_id, exercise_id, order_index, target_sets, target_reps, target_weight_kg)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    (tpl1_id, 3, 1, 3, "8-10", 40.0),   # Dřep 40 kg
                    (tpl1_id, 1, 2, 3, "8-10", 30.0),   # Bench 30 kg
                    (tpl1_id, 7, 3, 3, "8-12", 30.0),   # Přítahy 30 kg
                    (tpl1_id, 8, 4, 3, "8-12", 20.0),   # OHP 20 kg
                ],
            )

            cur2 = conn.execute(
                """
                INSERT INTO workout_templates (user_id, name, description, focus, rest_seconds, is_public, share_token)
                VALUES (NULL, ?, ?, ?, 90, 1, ?)
                """,
                (
                    "Upper Body Push (Prsa, Ramena, Triceps)",
                    "Silově-objemový trénink horní poloviny těla.",
                    "Upper Body",
                    "sys-push-a",
                ),
            )
            tpl2_id = cur2.lastrowid
            conn.executemany(
                """
                INSERT INTO template_exercises (template_id, exercise_id, order_index, target_sets, target_reps, target_weight_kg)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    (tpl2_id, 1, 1, 4, "6-8", 30.0),    # Bench 30 kg
                    (tpl2_id, 2, 2, 3, "8-10", 12.5),   # Šikmý tlak jednoručky 12.5 kg
                    (tpl2_id, 8, 3, 3, "8-10", 20.0),   # OHP 20 kg
                    (tpl2_id, 9, 4, 4, "12-15", 6.0),   # Upažování 6 kg
                    (tpl2_id, 11, 5, 3, "10-12", 15.0), # Triceps kladka 15 kg
                ],
            )

        conn.commit()
    finally:
        conn.close()
