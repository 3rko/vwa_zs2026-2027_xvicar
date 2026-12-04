import os
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "repify.db"


def get_db_path() -> Path:
    env_path = os.environ.get("REPIFY_DB_PATH")
    if env_path:
        return Path(env_path)
    return DEFAULT_DB_PATH


def get_connection() -> sqlite3.Connection:
    db_path = get_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def get_db():
    conn = get_connection()
    try:
        yield conn
    finally:
        conn.close()


def _ensure_column(conn: sqlite3.Connection, table: str, column: str, definition: str) -> None:
    cols = [r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition};")


def _get_or_create_exercise(
    conn: sqlite3.Connection,
    name: str,
    muscle_group: str,
    description: str,
    equipment_type: str = "barbell",
) -> int:
    row = conn.execute(
        "SELECT id FROM exercises WHERE LOWER(name) = LOWER(?) AND COALESCE(is_global, 1) = 1 LIMIT 1",
        (name.strip(),),
    ).fetchone()
    if row:
        return int(row["id"])

    is_weighted = 0 if equipment_type == "bodyweight" else 1
    cur = conn.execute(
        """
        INSERT INTO exercises (name, muscle_group, description, is_weighted, equipment_type, is_global, created_by_user_id)
        VALUES (?, ?, ?, ?, ?, 1, NULL)
        """,
        (name.strip(), muscle_group.strip(), description.strip(), is_weighted, equipment_type),
    )
    return int(cur.lastrowid)


def _ensure_system_template(
    conn: sqlite3.Connection,
    share_token: str,
    name: str,
    description: str,
    focus: str,
    rest_seconds: int,
    items: list[tuple[str, str, str, str, int, str, float]],
) -> None:
    """Vytvoří systémovou šablonu a její cviky pouze pokud ještě neexistuje."""
    existing = conn.execute(
        "SELECT id FROM workout_templates WHERE share_token = ? LIMIT 1",
        (share_token,),
    ).fetchone()
    if existing:
        template_id = int(existing["id"])
    else:
        cur = conn.execute(
            """
            INSERT INTO workout_templates (user_id, name, description, focus, rest_seconds, is_public, share_token)
            VALUES (NULL, ?, ?, ?, ?, 1, ?)
            """,
            (name, description, focus, rest_seconds, share_token),
        )
        template_id = int(cur.lastrowid)

    current_count = conn.execute(
        "SELECT COUNT(*) AS cnt FROM template_exercises WHERE template_id = ?",
        (template_id,),
    ).fetchone()["cnt"]

    if current_count > 0:
        return

    for order_index, (ex_name, muscle, desc, eq_type, sets_cnt, reps_str, weight_kg) in enumerate(
        items, start=1
    ):
        ex_id = _get_or_create_exercise(conn, ex_name, muscle, desc, eq_type)
        conn.execute(
            """
            INSERT INTO template_exercises (template_id, exercise_id, order_index, target_sets, target_reps, target_weight_kg)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (template_id, ex_id, order_index, sets_cnt, reps_str, weight_kg),
        )


def init_db() -> None:
    conn = get_connection()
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
                gender TEXT DEFAULT 'male',
                goal TEXT DEFAULT 'maintain',
                workout_days TEXT DEFAULT 'Mon,Wed,Fri',
                friend_code TEXT UNIQUE,
                current_streak INTEGER DEFAULT 0,
                last_streak_date TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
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
                valid_from TEXT DEFAULT CURRENT_TIMESTAMP,
                valid_to TEXT,
                UNIQUE(user_id, role_id, valid_from)
            );

            CREATE TABLE IF NOT EXISTS exercises (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                muscle_group TEXT NOT NULL,
                description TEXT DEFAULT '',
                is_weighted INTEGER DEFAULT 1,
                equipment_type TEXT DEFAULT 'barbell',
                is_global INTEGER DEFAULT 1,
                created_by_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS workout_templates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
                name TEXT NOT NULL,
                description TEXT DEFAULT '',
                focus TEXT DEFAULT 'Full Body',
                rest_seconds INTEGER DEFAULT 90,
                is_public INTEGER DEFAULT 0,
                share_token TEXT UNIQUE,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS template_exercises (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                template_id INTEGER NOT NULL REFERENCES workout_templates(id) ON DELETE CASCADE,
                exercise_id INTEGER NOT NULL REFERENCES exercises(id) ON DELETE RESTRICT,
                order_index INTEGER NOT NULL DEFAULT 1,
                target_sets INTEGER NOT NULL DEFAULT 3,
                target_reps TEXT NOT NULL DEFAULT '8-12',
                target_weight_kg REAL DEFAULT 0.0
            );

            CREATE TABLE IF NOT EXISTS workout_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                template_id INTEGER REFERENCES workout_templates(id) ON DELETE SET NULL,
                start_time TEXT NOT NULL,
                end_time TEXT,
                total_tonnage_kg REAL DEFAULT 0.0,
                note TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'in_progress',
                rest_seconds INTEGER DEFAULT 90
            );

            CREATE TABLE IF NOT EXISTS workout_sets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                workout_log_id INTEGER NOT NULL REFERENCES workout_logs(id) ON DELETE CASCADE,
                exercise_id INTEGER NOT NULL REFERENCES exercises(id) ON DELETE RESTRICT,
                set_number INTEGER NOT NULL DEFAULT 1,
                weight_kg REAL DEFAULT 0.0,
                reps INTEGER DEFAULT 0,
                is_completed INTEGER DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS friendships (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                requester_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                addressee_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(requester_id, addressee_id)
            );
            """
        )

        _ensure_column(conn, "users", "height_cm", "REAL")
        _ensure_column(conn, "users", "weight_kg", "REAL")
        _ensure_column(conn, "users", "gender", "TEXT DEFAULT 'male'")
        _ensure_column(conn, "users", "goal", "TEXT DEFAULT 'maintain'")
        _ensure_column(conn, "users", "workout_days", "TEXT DEFAULT 'Mon,Wed,Fri'")
        _ensure_column(conn, "users", "friend_code", "TEXT")
        _ensure_column(conn, "users", "current_streak", "INTEGER DEFAULT 0")
        _ensure_column(conn, "users", "last_streak_date", "TEXT")
        _ensure_column(conn, "users", "created_at", "TEXT DEFAULT CURRENT_TIMESTAMP")

        _ensure_column(conn, "exercises", "description", "TEXT DEFAULT ''")
        _ensure_column(conn, "exercises", "is_weighted", "INTEGER DEFAULT 1")
        _ensure_column(conn, "exercises", "equipment_type", "TEXT DEFAULT 'barbell'")
        _ensure_column(conn, "exercises", "is_global", "INTEGER DEFAULT 1")
        _ensure_column(conn, "exercises", "created_by_user_id", "INTEGER")

        _ensure_column(conn, "workout_templates", "description", "TEXT DEFAULT ''")
        _ensure_column(conn, "workout_templates", "focus", "TEXT DEFAULT 'Full Body'")
        _ensure_column(conn, "workout_templates", "rest_seconds", "INTEGER DEFAULT 90")
        _ensure_column(conn, "workout_templates", "is_public", "INTEGER DEFAULT 0")
        _ensure_column(conn, "workout_templates", "share_token", "TEXT")
        _ensure_column(conn, "workout_templates", "created_at", "TEXT DEFAULT CURRENT_TIMESTAMP")

        _ensure_column(conn, "template_exercises", "target_weight_kg", "REAL DEFAULT 0.0")

        _ensure_column(conn, "workout_logs", "end_time", "TEXT")
        _ensure_column(conn, "workout_logs", "total_tonnage_kg", "REAL DEFAULT 0.0")
        _ensure_column(conn, "workout_logs", "note", "TEXT DEFAULT ''")
        _ensure_column(conn, "workout_logs", "status", "TEXT NOT NULL DEFAULT 'in_progress'")
        _ensure_column(conn, "workout_logs", "rest_seconds", "INTEGER DEFAULT 90")

        conn.execute("INSERT OR IGNORE INTO roles (code, name) VALUES ('athlete', 'Sportovec');")
        conn.execute("INSERT OR IGNORE INTO roles (code, name) VALUES ('admin', 'Administrátor');")

        _ensure_system_template(
            conn,
            share_token="SYS-FB-3X",
            name="Full Body 3x (Začátečník / Základ)",
            description="Komplexní trénink celého těla vhodný 3x týdně s předvyplněnými startovními váhami.",
            focus="Full Body",
            rest_seconds=90,
            items=[
                ("Barbell Back Squat", "Legs", "Dřep s velkou činkou na zádech", "barbell", 3, "8-10", 40.0),
                ("Barbell Bench Press", "Chest", "Tlak s velkou činkou na rovné lavici", "barbell", 3, "8-12", 50.0),
                ("Barbell Bent-Over Row", "Back", "Přítah velké činky v předklonu", "barbell", 3, "8-12", 40.0),
                ("Overhead Barbell Press", "Shoulders", "Tlaky s velkou činkou nad hlavu vestoje", "barbell", 3, "8-10", 30.0),
            ],
        )

        _ensure_system_template(
            conn,
            share_token="SYS-UPPER-PUSH",
            name="Upper Body Push (Prsa, Ramena, Triceps)",
            description="Silově-objemový trénink horní poloviny těla se zaměřením na tlaky.",
            focus="Upper Body",
            rest_seconds=90,
            items=[
                ("Barbell Bench Press", "Chest", "Tlak s velkou činkou na rovné lavici", "barbell", 4, "6-10", 50.0),
                ("Incline Dumbbell Press", "Chest", "Tlaky s jednoručkami na šikmé lavici", "dumbbell", 3, "8-12", 20.0),
                ("Overhead Barbell Press", "Shoulders", "Tlaky s velkou činkou nad hlavu vestoje", "barbell", 3, "8-10", 35.0),
                ("Tricep Pushdown", "Arms", "Stahování kladky na triceps", "dumbbell", 3, "10-15", 20.0),
            ],
        )

        _ensure_system_template(
            conn,
            share_token="SYS-PULL-BACK",
            name="Pull & Back (Záda, Zadní delty, Biceps)",
            description="Tahové cviky na záda, zadní ramena a paže.",
            focus="Pull",
            rest_seconds=90,
            items=[
                ("Barbell Deadlift", "Back", "Mrtvý tah s velkou činkou", "barbell", 3, "5-8", 60.0),
                ("Lat Pulldown", "Back", "Stahování horní kladky na hrudník", "dumbbell", 3, "8-12", 45.0),
                ("Barbell Bent-Over Row", "Back", "Přítah velké činky v předklonu", "barbell", 3, "8-12", 40.0),
                ("Barbell Bicep Curl", "Arms", "Bicepsový zdvih s velkou činkou", "barbell", 3, "10-12", 25.0),
            ],
        )

        _ensure_system_template(
            conn,
            share_token="SYS-LOWER-CORE",
            name="Lower Body & Core (Nohy a střed těla)",
            description="Silový trénink dolní poloviny těla.",
            focus="Legs",
            rest_seconds=120,
            items=[
                ("Barbell Back Squat", "Legs", "Dřep s velkou činkou na zádech", "barbell", 4, "6-10", 45.0),
                ("Romanian Deadlift", "Legs", "Rumunský mrtvý tah na zadní stranu stehen", "barbell", 3, "8-12", 50.0),
                ("Leg Press", "Legs", "Legpress na stroji", "dumbbell", 3, "10-15", 80.0),
            ],
        )

        _ensure_system_template(
            conn,
            share_token="SYS-PPL-PUSH",
            name="Push / Pull / Legs – Push",
            description="Tlaky na hrudník, ramena a triceps.",
            focus="Push",
            rest_seconds=90,
            items=[
                ("Barbell Bench Press", "Chest", "Tlak s velkou činkou na rovné lavici", "barbell", 4, "6-10", 50.0),
                ("Incline Dumbbell Press", "Chest", "Tlaky s jednoručkami na šikmé lavici", "dumbbell", 3, "8-12", 20.0),
                ("Overhead Barbell Press", "Shoulders", "Tlaky s velkou činkou nad hlavu vestoje", "barbell", 3, "8-10", 35.0),
            ],
        )

        _ensure_system_template(
            conn,
            share_token="SYS-PPL-PULL",
            name="Push / Pull / Legs – Pull",
            description="Tahové cviky na záda, zadní delty a biceps.",
            focus="Pull",
            rest_seconds=90,
            items=[
                ("Barbell Deadlift", "Back", "Mrtvý tah s velkou činkou", "barbell", 3, "5-8", 60.0),
                ("Lat Pulldown", "Back", "Stahování horní kladky na hrudník", "dumbbell", 3, "8-12", 45.0),
                ("Barbell Bicep Curl", "Arms", "Bicepsový zdvih s velkou činkou", "barbell", 3, "10-12", 25.0),
            ],
        )

        _ensure_system_template(
            conn,
            share_token="SYS-UPPER-BODY",
            name="Upper Body (Horní polovina těla)",
            description="Vyvážený rozpis pro prsa, záda, ramena i paže.",
            focus="Upper Body",
            rest_seconds=90,
            items=[
                ("Barbell Bench Press", "Chest", "Tlak s velkou činkou na rovné lavici", "barbell", 3, "8-10", 50.0),
                ("Lat Pulldown", "Back", "Stahování horní kladky na hrudník", "dumbbell", 3, "8-12", 45.0),
                ("Overhead Barbell Press", "Shoulders", "Tlaky s velkou činkou nad hlavu vestoje", "barbell", 3, "8-10", 30.0),
                ("Barbell Bicep Curl", "Arms", "Bicepsový zdvih s velkou činkou", "barbell", 3, "10-12", 25.0),
            ],
        )

        conn.commit()
    finally:
        conn.close()
