import sqlite3
from typing import Annotated, Optional
from fastapi import Cookie, Depends, HTTPException
from app.database import get_db
from app.repositories import roles as roles_repo
from app.repositories import users as users_repo
from app.security import over_token

Db = Annotated[sqlite3.Connection, Depends(get_db)]


def get_optional_user(
    db: Db,
    access_token: Optional[str] = Cookie(default=None),
) -> Optional[dict]:
    """Ověří JWT z HttpOnly cookie a načte uživatele i jeho aktuální role."""
    if not access_token:
        return None
    user_id = over_token(access_token)
    if user_id is None:
        return None
    row = users_repo.podle_id(db, user_id)
    if row is None:
        return None
    user = dict(row)
    user["roles"] = roles_repo.aktualni_role(db, user_id)
    return user


MaybeUser = Annotated[Optional[dict], Depends(get_optional_user)]


def get_current_user(user: MaybeUser) -> dict:
    """Vyžaduje přihlášeného uživatele, jinak vyhodí HTTP 401."""
    if user is None:
        raise HTTPException(status_code=401, detail="Pro přístup se musíte přihlásit.")
    return user


CurrentUser = Annotated[dict, Depends(get_current_user)]


def require_role(*povolene_role: str):
    """Továrna na závislost kontrolující oprávnění dle role (HTTP 403)."""
    def kontrola(user: CurrentUser) -> dict:
        if not set(user.get("roles", [])) & set(povolene_role):
            raise HTTPException(status_code=403, detail="Nemáte oprávnění k této akci.")
        return user

    return kontrola


AdminUser = Annotated[dict, Depends(require_role("admin"))]
