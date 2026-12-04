import os
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "repify.db"

POPISY_CVIKU: dict[str, str] = {
    "Barbell Back Squat": (
        "Cvik na stehna a hýždě. Osa leží na trapézech (ne na krku), chodidla máš zhruba na šířku ramen "
        "a mírně vytočená ven. S nádechem jdi pánví vzad a dolů do hlubšího dřepu, kolena tlač směrem "
        "přes špičky a drž rovný trup. Přes celá chodidla se zatlačením do podlahy vrať zpět nahoru."
    ),
    "Barbell Bench Press": (
        "Cvik na prsní svaly, přední ramena a triceps. Lehni si na lavici, oči měj pod osou, lopatky stáhni "
        "k sobě a chodidla pevně opři o zem. Uchyt osu o něco šířeji než na šířku ramen, s nádechem ji "
        "kontrolovaně spusť ke spodní části hrudníku a plynule vytlač zpět nahoru (lokty svírají s trupem "
        "zhruba 45–75°, nejdou úplně do strany)."
    ),
    "Barbell Bent-Over Row": (
        "Cvik na zádové svaly a zadní část ramen. Postav se na šířku boků, mírně pokrč kolena a předkloň "
        "trup zhruba o 45° s rovnými zády a zpevněným středem těla. Tahem loktů dozadu přitahuj osu ke spodní "
        "části břicha či hrudníku, nahoře na vteřinu zatni záda a pomalu osu spouštěj zpět dolů bez trhání trupem."
    ),
    "Overhead Barbell Press": (
        "Cvik na ramena a triceps. Postav se na šířku boků, zpevni břicho i hýždě a osu drž v přední "
        "opěrné poloze na klíčních kostech / předních ramenech. Vytlač osu plynule nad hlavu, lehce prostrč "
        "hlavu vpřed mezi paže (bez nadměrného prohýbání v bedrech) a kontrolovaně ji vrať zpět na ramena."
    ),
    "Incline Dumbbell Press": (
        "Cvik na horní část prsních svalů a ramena. Nastav sklon lavice zhruba na 30–45°, opři lopatky "
        "a jednoručky drž nad hrudníkem. S nádechem je pomalu spouštěj po stranách hrudníku dolů a plynule "
        "vytlač nahoru, aniž bys nahoře narážel činkami o sebe."
    ),
    "Tricep Pushdown": (
        "Izolovaný cvik na zadní stranu paží (triceps). Postav se čelem ke kladce, uchop adaptér (lanový "
        "nebo rovný), lokty přilep pevně k tělu a lehce se nakloň dopředu. Stahuj adaptér dolů, dokud "
        "nenatáhneš paže v loktech, nahoře triceps zatni a pomalu vrať zpět nahoru – lokty se přitom nehýbou."
    ),
    "Barbell Deadlift": (
        "Komplexní cvik na zadní řetězec (sedací svaly, hamstringy, záda). Postav se k ose tak, aby byla nad "
        "středem chodidel, uchop ji na šířku ramen, srovnej záda do roviny, zpevni střed těla a odtlač se "
        "nohama od podlahy. Veď osu těsně u nohou až do vzpřímeného postoje a kontrolovaně ji polož zpět."
    ),
    "Lat Pulldown": (
        "Cvik na široký sval zádový a paže. Sedni si ke kladce, zapři stehna pod opěrku a uchop tyč "
        "širším úchopem. Začni pohyb stažením ramen dolů a přitahováním tyče k horní části hrudníku, "
        "nahoře krátce zatni záda a pomalu vracej tyč zpět nahoru bez zaklánění celého trupu."
    ),
    "Barbell Bicep Curl": (
        "Základní cvik na přední stranu paží (bicepsy). Stůj rovně, lokty drž pevně u těla a zvedej osu "
        "obloukem nahoru bez houpání trupu. Nahoře biceps krátce zatni a osu kontrolovaně spouštěj až do "
        "téměř úplného natažení paží."
    ),
    "Romanian Deadlift": (
        "Cvik na zadní stranu stehen (hamstringy) a hýždě. Drž osu v natažených pažích před stehny, "
        "kolena měj jen lehce pokrčená a s rovnými zády posouvej pánev dozadu, dokud ucítíš tah v hamstringách. "
        "Poté zpevni hýždě a hamstringy a vrať se zpět do vzpřímeného postoje."
    ),
    "Leg Press": (
        "Cvik na stehna a hýždě na stroji. Sedni si tak, aby záda i hýždě byly pevně opřené, chodidla dej "
        "na desku na šířku ramen a odjisti závaží. Kontrolovaně spouštěj desku k sobě (kolena nepadají "
        "dovnitř a kostrč se neodlepuje od sedáku) a plynule vytlač zpět nahoru, nepropínej lokty ani kolena "
        "nadoraz silou."
    ),
    "Hanging Leg Raises": (
        "Cvik na spodní část břišních svalů a kyčelní flexory. Zavěs se na hrazdu (nebo se opři předloktími "
        "o opěrku na břicho), zpevni trup a bez houpání zvedej natažené nebo mírně pokrčené nohy před sebe "
        "až zhruba do vodorovné polohy či výše, přičemž lehce podsadíš pánev. Pomalu je vracej zpět dolů."
    ),
    "Plank": (
        "Izometrický cvik na hluboký stabilizační systém a břicho. Opři se o předloktí (lokty jsou přímo "
        "pod rameny) a o špičky nohou, zpevni hýždě i břicho a drž tělo v jedné rovné linii od hlavy po paty. "
        "Neprohýbej bedra dolů ani nevystrkuj zadek příliš vysoko a dýchej plynule."
    ),
    "Bulgarian Split Squat": (
        "Jednostranný cvik na stehna a hýždě. Postav se zády k lavičce zhruba krok před ni, nárt zadní nohy "
        "opři o lavičku a přední chodidlo měj pevně na zemi. S rovným trupem klesej dolů pokrčením obou "
        "kolen (přední koleno směřuje přes špičku) a odtlačením přes přední patu se vrať zpět nahoru."
    ),
    "Dumbbell Lateral Raise": (
        "Izolovaný cvik na střední (boční) hlavu ramen pro jejich optickou šířku. Drž jednoručky u boků "
        "s mírným pokrčením v loktech a zvedej paže do stran zhruba do výšky ramen. Veď pohyb lokty nahoru, "
        "nešvihni trupem a činky spouštěj pomalu zpět dolů."
    ),
}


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


def _sync_exercise_descriptions(conn: sqlite3.Connection) -> None:
    """Doplní nebo zpřesní popisy výchozích globálních cviků."""
    for name, desc in POPISY_CVIKU.items():
        conn.execute(
            """
            UPDATE exercises
            SET description = ?
            WHERE LOWER(name) = LOWER(?)
              AND COALESCE(is_global, 1) = 1
              AND (description IS NULL OR TRIM(description) = '' OR LENGTH(TRIM(description)) < 65)
            """,
            (desc, name),
        )


def _get_or_create_exercise(
    conn: sqlite3.Connection,
    name: str,
    muscle_group: str,
    description: str,
    equipment_type: str = "barbell",
) -> int:
    final_desc = POPISY_CVIKU.get(name.strip(), description.strip())
    row = conn.execute(
        "SELECT id FROM exercises WHERE LOWER(name) = LOWER(?) AND COALESCE(is_global, 1) = 1 LIMIT 1",
        (name.strip(),),
    ).fetchone()
    if row:
        if final_desc:
            conn.execute(
                """
                UPDATE exercises
                SET description = ?
                WHERE id = ? AND (description IS NULL OR TRIM(description) = '' OR LENGTH(TRIM(description)) < 65)
                """,
                (final_desc, int(row["id"])),
            )
        return int(row["id"])

    is_weighted = 0 if equipment_type == "bodyweight" else 1
    cur = conn.execute(
        """
        INSERT INTO exercises (name, muscle_group, description, is_weighted, equipment_type, is_global, created_by_user_id)
        VALUES (?, ?, ?, ?, ?, 1, NULL)
        """,
        (name.strip(), muscle_group.strip(), final_desc, is_weighted, equipment_type),
    )
    return int(cur.lastrowid)


def _ensure_system_template(
    conn: sqlite3.Connection,
    share_token: str,
    name: str,
    description: str,
    focus: str,
    rest_seconds: int,
    items: list[tuple[str, str, str, int, str, float]],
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

    for order_index, (ex_name, muscle, eq_type, sets_cnt, reps_str, weight_kg) in enumerate(
        items, start=1
    ):
        ex_id = _get_or_create_exercise(conn, ex_name, muscle, POPISY_CVIKU.get(ex_name, ""), eq_type)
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
                ("Barbell Back Squat", "Legs", "barbell", 3, "8-10", 40.0),
                ("Barbell Bench Press", "Chest", "barbell", 3, "8-12", 50.0),
                ("Barbell Bent-Over Row", "Back", "barbell", 3, "8-12", 40.0),
                ("Overhead Barbell Press", "Shoulders", "barbell", 3, "8-10", 30.0),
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
                ("Barbell Bench Press", "Chest", "barbell", 4, "6-10", 50.0),
                ("Incline Dumbbell Press", "Chest", "dumbbell", 3, "8-12", 20.0),
                ("Overhead Barbell Press", "Shoulders", "barbell", 3, "8-10", 35.0),
                ("Tricep Pushdown", "Arms", "dumbbell", 3, "10-15", 20.0),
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
                ("Barbell Deadlift", "Back", "barbell", 3, "5-8", 60.0),
                ("Lat Pulldown", "Back", "dumbbell", 3, "8-12", 45.0),
                ("Barbell Bent-Over Row", "Back", "barbell", 3, "8-12", 40.0),
                ("Barbell Bicep Curl", "Arms", "barbell", 3, "10-12", 25.0),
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
                ("Barbell Back Squat", "Legs", "barbell", 4, "6-10", 45.0),
                ("Romanian Deadlift", "Legs", "barbell", 3, "8-12", 50.0),
                ("Leg Press", "Legs", "dumbbell", 3, "10-15", 80.0),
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
                ("Barbell Bench Press", "Chest", "barbell", 4, "6-10", 50.0),
                ("Incline Dumbbell Press", "Chest", "dumbbell", 3, "8-12", 20.0),
                ("Overhead Barbell Press", "Shoulders", "barbell", 3, "8-10", 35.0),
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
                ("Barbell Deadlift", "Back", "barbell", 3, "5-8", 60.0),
                ("Lat Pulldown", "Back", "dumbbell", 3, "8-12", 45.0),
                ("Barbell Bicep Curl", "Arms", "barbell", 3, "10-12", 25.0),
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
                ("Barbell Bench Press", "Chest", "barbell", 3, "8-10", 50.0),
                ("Lat Pulldown", "Back", "dumbbell", 3, "8-12", 45.0),
                ("Overhead Barbell Press", "Shoulders", "barbell", 3, "8-10", 30.0),
                ("Barbell Bicep Curl", "Arms", "barbell", 3, "10-12", 25.0),
            ],
        )

        _sync_exercise_descriptions(conn)

        conn.commit()
    finally:
        conn.close()
