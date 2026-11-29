import secrets
import sqlite3
from typing import Optional


def podle_id(db: sqlite3.Connection, user_id: int) -> Optional[dict]:
    return db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def podle_username(db: sqlite3.Connection, username: str) -> Optional[dict]:
    return db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()


def podle_emailu(db: sqlite3.Connection, email: str) -> Optional[dict]:
    return db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()


def vytvor(db: sqlite3.Connection, username: str, email: str, password_hash: str) -> dict:
    # Vygenerujeme unikátní zvací kód pro přátele (např. REP-A1B2C3)
    friend_code = f"REP-{secrets.token_hex(3).upper()}"
    cur = db.execute(
        """
        INSERT INTO users (username, email, password_hash, friend_code)
        VALUES (?, ?, ?, ?)
        """,
        (username, email, password_hash, friend_code),
    )
    return podle_id(db, cur.lastrowid)

def uprav_profil(
    db: sqlite3.Connection,
    user_id: int,
    height_cm: float,
    weight_kg: float,
    gender: str,
    goal: str,
    workout_days: str,
) -> None:
    """Aktualizuje tělesné parametry a zvolené tréninkové dny uživatele."""
    db.execute(
        """
        UPDATE users
        SET height_cm = ?,
            weight_kg = ?,
            gender = ?,
            goal = ?,
            workout_days = ?
        WHERE id = ?
        """,
        (height_cm, weight_kg, gender, goal, workout_days, user_id),
    )
