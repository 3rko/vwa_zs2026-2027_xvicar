import hashlib
import hmac
import os
from datetime import datetime, timedelta, timezone
from typing import Optional
import jwt

# Tajný klíč pro podpis JWT (v ostrém provozu z proměnné prostředí)
SECRET_KEY = os.getenv("SECRET_KEY", "repify-tajny-klic-vwa-2026-mendelu")
ALGORITHM = "HS256"
TOKEN_EXPIRE_MINUTES = 60


def hash_hesla(heslo: str) -> str:
    """Vytvoří kryptografický hash hesla se solí pomocí scrypt."""
    sul = os.urandom(16)
    odvozeny = hashlib.scrypt(
        heslo.encode("utf-8"),
        salt=sul,
        n=2**14,
        r=8,
        p=1,
    )
    return f"{sul.hex()}:{odvozeny.hex()}"


def over_heslo(heslo: str, ulozeny_hash: str) -> bool:
    """Ověří heslo proti uloženému hashi v konstantním čase."""
    try:
        sul_hex, hash_hex = ulozeny_hash.split(":", 1)
        sul = bytes.fromhex(sul_hex)
        ocekavany = bytes.fromhex(hash_hex)
    except ValueError:
        return False

    odvozeny = hashlib.scrypt(
        heslo.encode("utf-8"),
        salt=sul,
        n=2**14,
        r=8,
        p=1,
    )
    return hmac.compare_digest(odvozeny, ocekavany)


def vytvor_token(uzivatel_id: int) -> str:
    """Vydá podepsaný JWT token obsahující ID uživatele a expiraci."""
    nyni = datetime.now(timezone.utc)
    payload = {
        "sub": str(uzivatel_id),
        "iat": nyni,
        "exp": nyni + timedelta(minutes=TOKEN_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def over_token(token: str) -> Optional[int]:
    """Ověří podpis a platnost JWT tokenu. Vrátí ID uživatele, nebo None."""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        sub = payload.get("sub")
        return int(sub) if sub is not None else None
    except (jwt.PyJWTError, ValueError):
        return None
