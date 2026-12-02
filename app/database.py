import sqlite3
from pathlib import Path
from typing import Iterator

DB_PATH = Path(__file__).resolve().parent / "repify.db"


DETAILNI_POPISKY_CVIKU: dict[str, str] = {
    "Barbell Bench Press": (
        "Základní tlakový cvik na prsa, přední ramena a tricepsy. "
        "Lehni si na lavici, oči měj pod osou, chodidla pevně na zemi a lopatky stáhni k sobě. "
        "Spouštěj osu kontrolovaně ke spodní části hrudníku (lokty zhruba v úhlu 45° od trupu) a vytlač zpět nahoru."
    ),
    "Incline Dumbbell Press": (
        "Tlak s jednoručkami na šikmé lavici zaměřený na horní část prsních svalů a přední ramena. "
        "Nastav sklon lavice zhruba na 30–45°, opři hlavu i záda a spouštěj činky vedle hrudníku. "
        "Nahoře činky netřískni o sebe – udržuj stálé napětí ve svalech a kontroluj pohyb dolů."
    ),
    "Barbell Back Squat": (
        "Komplexní cvik na stehna (kvadricepsy), hýždě a střed těla. "
        "Osu polož na horní trapézy (nikoli na krk), zpevni břicho a záda. "
        "S nádechem jdi pánví vzad a dolů – kolena směřují ve směru špiček, paty zůstávají na zemi a trup drží pevný."
    ),
    "Romanian Deadlift": (
        "Cvik zaměřený na zadní stranu stehen (hamstringy), hýždě a vzpřimovače páteře. "
        "S mírně pokrčenými koleny posouvej pánev vzad a spouštěj osu podél stehen jen tak nízko, dokud udržíš rovná záda. "
        "Jakmile ucítíš tah v hamstringách, zatni hýždě a vrať se zpět do výchozího postoje."
    ),
    "Conventional Deadlift": (
        "Komplexní silový tah zapojující celá záda, hýždě, stehna i úchop. "
        "Postav se k ose tak, aby byla nad středem chodidla, uchop ji, srovnej záda do neutrální polohy a zpevni střed těla. "
        "Zvedej osu plynule zatlačením nohama do země a drž činku co nejblíže u těla až do vzpřímeného postoje."
    ),
    "Pull-Ups": (
        "Cvik s vlastní vahou na široká záda, zadní ramena a bicepsy. "
        "Uchop hrazdu širším úchopem, ramena stáhni dolů od uší a zpevni střed těla. "
        "Tahem loktů dolů a lehce vzad se přitáhni bradou nad úroveň hrazdy a kontrolovaně se vrať dolů."
    ),
    "Barbell Bent-Over Row": (
        "Přítahy velké činky v předklonu pro tloušťku zad, mezilopatkové svaly a biceps. "
        "Předkloň trup zhruba do 45° s rovnými zády a zpevněným břichem. "
        "Táhni osu směrem k dolní části hrudníku / břichu, lokty veď podél těla a nahoře krátce zatni lopatky."
    ),
    "Overhead Barbell Press": (
        "Silový tlak vestoje na ramena, tricepsy a střed těla. "
        "Stůj pevně s chodidly na šířku ramen, zatni hýždě i břicho, aby se neprohýbala bedra. "
        "Vytlač osu nad hlavu (hlavu lehce provlékni vpřed, jakmile osa mine obličej) a vrať ji zpět na klíční kosti."
    ),
    "Dumbbell Lateral Raises": (
        "Izolovaný cvik na střední (boční) hlavu ramen pro jejich optickou šířku. "
        "Drž jednoručky u boků s mírným pokrčením v loktech a zvedej paže do stran zhruba do výšky ramen. "
        "Zvedej pohyb vedením loktů nahoru, nešvihni trupem a činky spouštěj pomalu."
    ),
    "Barbell Bicep Curl": (
        "Základní cvik na přední stranu paží (bicepsy). "
        "Stůj rovně, lokty drž pevně u těla a zvedej osu obloukem nahoru bez houpání trupu. "
        "Nahoře biceps krátce zatni a osu kontrolovaně spouštěj až do téměř úplného natažení paží."
    ),
    "Tricep Cable Pushdown": (
        "Cvik na horní kladce zaměřený na všechny tři hlavy tricepsu. "
        "Postav se mírně od kladky, lokty zafixuj u boků a stahuj adaptér dolů, dokud paže nenatáhneš. "
        "Nepohybuj rameny dopředu ani dozadu – pracuje jen předloktí v loketním kloubu."
    ),
}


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
    """Bezpečně doplní nové sloupce do existující databáze."""
    user_cols = {r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()}
    if "last_streak_date" not in user_cols:
        conn.execute("ALTER TABLE users ADD COLUMN last_streak_date TEXT")

    ex_cols = {r["name"] for r in conn.execute("PRAGMA table_info(exercises)").fetchall()}
    if "equipment_type" not in ex_cols:
        conn.execute("ALTER TABLE exercises ADD COLUMN equipment_type TEXT NOT NULL DEFAULT 'barbell'")

    tpl_cols = {r["name"] for r in conn.execute("PRAGMA table_info(workout_templates)").fetchall()}
    if "rest_seconds" not in tpl_cols:
        conn.execute("ALTER TABLE workout_templates ADD COLUMN rest_seconds INTEGER NOT NULL DEFAULT 90")

    te_cols = {r["name"] for r in conn.execute("PRAGMA table_info(template_exercises)").fetchall()}
    if "target_weight_kg" not in te_cols:
        conn.execute("ALTER TABLE template_exercises ADD COLUMN target_weight_kg REAL NOT NULL DEFAULT 0")


def _dopln_detailni_popisky_cviku(conn: sqlite3.Connection) -> None:
    """Aktualizuje popisky známých cviků tak, aby byly srozumitelné a podrobné."""
    for nazev, popis in DETAILNI_POPISKY_CVIKU.items():
        conn.execute(
            "UPDATE exercises SET description = ? WHERE LOWER(TRIM(name)) = LOWER(TRIM(?))",
            (popis, nazev),
        )


def _odstran_duplicitni_cviky(conn: sqlite3.Connection) -> None:
    """Sloučí vazby na nejnižší ID daného cviku a smaže duplicitní záznamy v exercises."""
    duplicity = conn.execute(
        """
        SELECT LOWER(TRIM(name)) AS klic, MIN(id) AS hlavni_id
        FROM exercises
        GROUP BY LOWER(TRIM(name))
        HAVING COUNT(*) > 1
        """
    ).fetchall()

    for d in duplicity:
        hlavni_id = int(d["hlavni_id"])
        klic = d["klic"]
        ostatni = conn.execute(
            "SELECT id FROM exercises WHERE LOWER(TRIM(name)) = ? AND id != ?",
            (klic, hlavni_id),
        ).fetchall()
        for o in ostatni:
            duplicitni_id = int(o["id"])
            conn.execute(
                "UPDATE template_exercises SET exercise_id = ? WHERE exercise_id = ?",
                (hlavni_id, duplicitni_id),
            )
            conn.execute(
                "UPDATE workout_sets SET exercise_id = ? WHERE exercise_id = ?",
                (hlavni_id, duplicitni_id),
            )
            conn.execute(
                "DELETE FROM exercises WHERE id = ?",
                (duplicitni_id,),
            )


def _vycisti_a_obnov_systemove_sablony(conn: sqlite3.Connection) -> None:
    """Odstraní rozbité/duplicitní systémové šablony a naplní čisté šablony s nenulovými váhami."""
    rozbite = conn.execute(
        """
        SELECT wt.id
        FROM workout_templates wt
        WHERE wt.user_id IS NULL
          AND (
              EXISTS (
                  SELECT 1 FROM template_exercises te
                  WHERE te.template_id = wt.id AND COALESCE(te.target_weight_kg, 0) <= 0
              )
              OR (
                  SELECT COUNT(*) FROM template_exercises te WHERE te.template_id = wt.id
              ) > (
                  SELECT COUNT(DISTINCT te2.exercise_id) FROM template_exercises te2 WHERE te2.template_id = wt.id
              )
          )
        """
    ).fetchall()

    for r in rozbite:
        conn.execute("DELETE FROM workout_templates WHERE id = ?", (r["id"],))

    def _id_cviku(nazev: str) -> int:
        radek = conn.execute(
            "SELECT id FROM exercises WHERE LOWER(TRIM(name)) = LOWER(TRIM(?)) ORDER BY id ASC LIMIT 1",
            (nazev,),
        ).fetchone()
        if radek:
            return int(radek["id"])
        popis = DETAILNI_POPISKY_CVIKU.get(nazev, "")
        cur = conn.execute(
            "INSERT INTO exercises (name, muscle_group, description, is_weighted, equipment_type, is_global) VALUES (?, 'Full Body', ?, 1, 'barbell', 1)",
            (nazev, popis),
        )
        return int(cur.lastrowid)

    sablony_definice = [
        (
            "sys-fullbody-3x",
            "Full Body 3x (Začátečník / Základ)",
            "Komplexní trénink celého těla vhodný 3x týdně s předvyplněnými startovními váhami.",
            "Full Body",
            90,
            [
                (_id_cviku("Barbell Back Squat"), 1, 3, "8-10", 40.0),
                (_id_cviku("Barbell Bench Press"), 2, 3, "8-10", 30.0),
                (_id_cviku("Barbell Bent-Over Row"), 3, 3, "8-12", 30.0),
                (_id_cviku("Overhead Barbell Press"), 4, 3, "8-12", 20.0),
            ],
        ),
        (
            "sys-upper-push",
            "Upper Body Push (Prsa, Ramena, Triceps)",
            "Silově-objemový trénink horní poloviny těla se zaměřením na tlaky.",
            "Upper Body",
            90,
            [
                (_id_cviku("Barbell Bench Press"), 1, 4, "6-8", 35.0),
                (_id_cviku("Incline Dumbbell Press"), 2, 3, "8-10", 14.0),
                (_id_cviku("Overhead Barbell Press"), 3, 3, "8-10", 22.5),
                (_id_cviku("Dumbbell Lateral Raises"), 4, 4, "12-15", 6.0),
                (_id_cviku("Tricep Cable Pushdown"), 5, 3, "10-12", 15.0),
            ],
        ),
        (
            "sys-pull-back",
            "Pull & Back (Záda, Zadní delty, Biceps)",
            "Tahové cviky na záda, zadní ramena a paže.",
            "Pull",
            90,
            [
                (_id_cviku("Conventional Deadlift"), 1, 3, "5-6", 60.0),
                (_id_cviku("Barbell Bent-Over Row"), 2, 3, "8-10", 35.0),
                (_id_cviku("Dumbbell Lateral Raises"), 3, 3, "12-15", 6.0),
                (_id_cviku("Barbell Bicep Curl"), 4, 3, "10-12", 20.0),
            ],
        ),
        (
            "sys-legs-lower",
            "Lower Body & Core (Nohy a střed těla)",
            "Silový trénink dolní poloviny těla.",
            "Legs",
            120,
            [
                (_id_cviku("Barbell Back Squat"), 1, 4, "6-8", 45.0),
                (_id_cviku("Romanian Deadlift"), 2, 3, "8-10", 40.0),
                (_id_cviku("Barbell Bench Press"), 3, 3, "8-10", 30.0),
            ],
        ),
    ]

    for token, nazev, popis, zamereni, pauza, cviky_seznam in sablony_definice:
        existuje = conn.execute(
            "SELECT id FROM workout_templates WHERE share_token = ? AND user_id IS NULL",
            (token,),
        ).fetchone()
        if not existuje:
            cur = conn.execute(
                """
                INSERT INTO workout_templates (user_id, name, description, focus, rest_seconds, is_public, share_token)
                VALUES (NULL, ?, ?, ?, ?, 1, ?)
                """,
                (nazev, popis, zamereni, pauza, token),
            )
            tpl_id = cur.lastrowid
            for ex_id, poradi, serie, opakovani, vaha in cviky_seznam:
                conn.execute(
                    """
                    INSERT INTO template_exercises
                        (template_id, exercise_id, order_index, target_sets, target_reps, target_weight_kg)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (tpl_id, ex_id, poradi, serie, opakovani, vaha),
                )


def init_db() -> None:
    """Vytvoří tabulky, doplní nové sloupce, odstraní duplicity a vloží výchozí data."""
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
                equipment_type TEXT NOT NULL DEFAULT 'barbell',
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
        _odstran_duplicitni_cviky(conn)

        conn.execute("INSERT OR IGNORE INTO roles (code, name) VALUES (?, ?)", ("athlete", "Sportovec"))
        conn.execute("INSERT OR IGNORE INTO roles (code, name) VALUES (?, ?)", ("admin", "Administrátor"))

        pocet_cviku = conn.execute("SELECT COUNT(*) AS cnt FROM exercises").fetchone()["cnt"]
        if pocet_cviku == 0:
            cviky = [
                ("Barbell Bench Press", "Chest", DETAILNI_POPISKY_CVIKU["Barbell Bench Press"], 1, "barbell", 1),
                ("Incline Dumbbell Press", "Chest", DETAILNI_POPISKY_CVIKU["Incline Dumbbell Press"], 1, "dumbbell", 1),
                ("Barbell Back Squat", "Legs", DETAILNI_POPISKY_CVIKU["Barbell Back Squat"], 1, "barbell", 1),
                ("Romanian Deadlift", "Legs", DETAILNI_POPISKY_CVIKU["Romanian Deadlift"], 1, "barbell", 1),
                ("Conventional Deadlift", "Back", DETAILNI_POPISKY_CVIKU["Conventional Deadlift"], 1, "barbell", 1),
                ("Pull-Ups", "Back", DETAILNI_POPISKY_CVIKU["Pull-Ups"], 0, "bodyweight", 1),
                ("Barbell Bent-Over Row", "Back", DETAILNI_POPISKY_CVIKU["Barbell Bent-Over Row"], 1, "barbell", 1),
                ("Overhead Barbell Press", "Shoulders", DETAILNI_POPISKY_CVIKU["Overhead Barbell Press"], 1, "barbell", 1),
                ("Dumbbell Lateral Raises", "Shoulders", DETAILNI_POPISKY_CVIKU["Dumbbell Lateral Raises"], 1, "dumbbell", 1),
                ("Barbell Bicep Curl", "Arms", DETAILNI_POPISKY_CVIKU["Barbell Bicep Curl"], 1, "barbell", 1),
                ("Tricep Cable Pushdown", "Arms", DETAILNI_POPISKY_CVIKU["Tricep Cable Pushdown"], 1, "dumbbell", 1),
            ]
            conn.executemany(
                "INSERT INTO exercises (name, muscle_group, description, is_weighted, equipment_type, is_global) VALUES (?, ?, ?, ?, ?, ?)",
                cviky,
            )
        else:
            _dopln_detailni_popisky_cviku(conn)

        _vycisti_a_obnov_systemove_sablony(conn)

        conn.commit()
    finally:
        conn.close()
