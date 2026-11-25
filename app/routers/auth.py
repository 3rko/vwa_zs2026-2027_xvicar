import sqlite3
from pathlib import Path
from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from app.dependencies import Db, MaybeUser
from app.repositories import roles as roles_repo
from app.repositories import users as users_repo
from app.security import hash_hesla, over_heslo, vytvor_token

router = APIRouter(prefix="/auth", tags=["Autentizace"])
templates = Jinja2Templates(directory=Path(__file__).resolve().parent.parent / "templates")


@router.get("/register", response_class=HTMLResponse)
def stranka_registrace(request: Request, user: MaybeUser):
    if user:
        return RedirectResponse("/dashboard", status_code=303)
    return templates.TemplateResponse(request, "register.html", {"user": user})


@router.post("/register", response_class=HTMLResponse)
def zpracuj_registraci(
    request: Request,
    db: Db,
    username: str = Form(),
    email: str = Form(),
    password: str = Form(),
):
    username = username.strip()
    email = email.strip().lower()

    if len(username) < 3 or len(password) < 8:
        return templates.TemplateResponse(
            request,
            "register.html",
            {
                "user": None,
                "chyba": "Uživatelské jméno musí mít alespoň 3 znaky a heslo minimálně 8 znaků.",
                "username": username,
                "email": email,
            },
            status_code=400,
        )

    try:
        novy_uzivatel = users_repo.vytvor(db, username, email, hash_hesla(password))
        # Každý nově registrovaný uživatel dostane výchozí roli 'athlete'
        roles_repo.prirad_roli(db, novy_uzivatel["id"], "athlete")
    except sqlite3.IntegrityError:
        return templates.TemplateResponse(
            request,
            "register.html",
            {
                "user": None,
                "chyba": "Uživatel s tímto jménem nebo e-mailem již existuje.",
                "username": username,
                "email": email,
            },
            status_code=409,
        )

    return RedirectResponse("/auth/login?registered=1", status_code=303)


@router.get("/login", response_class=HTMLResponse)
def stranka_prihlaseni(request: Request, user: MaybeUser, registered: int = 0):
    if user:
        return RedirectResponse("/dashboard", status_code=303)
    return templates.TemplateResponse(
        request,
        "login.html",
        {"user": user, "uspesna_registrace": bool(registered)},
    )


@router.post("/login", response_class=HTMLResponse)
def zpracuj_prihlaseni(
    request: Request,
    db: Db,
    username: str = Form(),
    password: str = Form(),
):
    u = users_repo.podle_username(db, username.strip())
    if u is None or not over_heslo(password, u["password_hash"]):
        return templates.TemplateResponse(
            request,
            "login.html",
            {
                "user": None,
                "chyba": "Nesprávné uživatelské jméno nebo heslo.",
                "username": username,
            },
            status_code=401,
        )

    token = vytvor_token(u["id"])
    odpoved = RedirectResponse("/dashboard", status_code=303)
    odpoved.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        samesite="lax",
    )
    return odpoved


@router.post("/logout")
def odhlaseni():
    odpoved = RedirectResponse("/", status_code=303)
    odpoved.delete_cookie("access_token")
    return odpoved
