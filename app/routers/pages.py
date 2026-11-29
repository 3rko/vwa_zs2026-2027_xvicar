from datetime import datetime
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from app.dependencies import Db, MaybeUser
from app.repositories import templates as tpl_repo
from app.repositories import users as users_repo

router = APIRouter(tags=["Hlavní stránky"])
templates = Jinja2Templates(directory=Path(__file__).resolve().parent.parent / "templates")

DNY_V_TYDNU = [
    ("Mon", "Pondělí"),
    ("Tue", "Úterý"),
    ("Wed", "Středa"),
    ("Thu", "Čtvrtek"),
    ("Fri", "Pátek"),
    ("Sat", "Sobota"),
    ("Sun", "Neděle"),
]


def spocitej_makra(user: dict) -> Optional[dict]:
    """Vypočítá TDEE a rozpad maker (B/S/T) podle tělesných parametrů uživatele."""
    vaha = user.get("weight_kg")
    vyska = user.get("height_cm")
    if not vaha or not vyska:
        return None

    # Mifflin-St Jeor odhad BMR (pro zjednodušení uvažujeme věk 25 let)
    if user.get("gender") == "female":
        bmr = 10 * vaha + 6.25 * vyska - 5 * 25 - 161
    else:
        bmr = 10 * vaha + 6.25 * vyska - 5 * 25 + 5

    # Aktivita mírně zvýšená díky silovému tréninku (1.55)
    tdee = bmr * 1.55
    cil = user.get("goal") or "maintain"
    if cil == "bulk":
        kalorie = round(tdee + 300)
    elif cil == "cut":
        kalorie = round(tdee - 400)
    else:
        kalorie = round(tdee)

    bilkoviny = round(vaha * 2.0)       # 2g na kg hmotnosti
    tuky = round(vaha * 0.9)            # 0.9g na kg hmotnosti
    sacharidy = max(50, round((kalorie - (bilkoviny * 4 + tuky * 9)) / 4))

    return {
        "kalorie": kalorie,
        "bilkoviny": bilkoviny,
        "sacharidy": sacharidy,
        "tuky": tuky,
    }


@router.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request, db: Db, user: MaybeUser):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    dnes_kod = datetime.now().strftime("%a")  # např. 'Sun', 'Mon', 'Wed'
    zvolene_dny = (user.get("workout_days") or "").split(",")
    je_treninkovy_den = dnes_kod in zvolene_dny

    moje_sablony = tpl_repo.uzivatelovy_sablony(db, user["id"])
    systemove = tpl_repo.systemove_sablony(db)
    makra = spocitej_makra(user)

    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {
            "user": user,
            "je_treninkovy_den": je_treninkovy_den,
            "dnes_kod": dnes_kod,
            "moje_sablony": moje_sablony,
            "systemove": systemove,
            "makra": makra,
        },
    )


@router.get("/profile", response_class=HTMLResponse)
def profil_stranka(request: Request, user: MaybeUser, ulozeno: int = 0):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    zvolene_dny = (user.get("workout_days") or "").split(",")
    makra = spocitej_makra(user)

    return templates.TemplateResponse(
        request,
        "profile.html",
        {
            "user": user,
            "dny_v_tydnu": DNY_V_TYDNU,
            "zvolene_dny": zvolene_dny,
            "makra": makra,
            "ulozeno": bool(ulozeno),
        },
    )


@router.post("/profile", response_class=HTMLResponse)
def profil_ulozit(
    db: Db,
    user: MaybeUser,
    height_cm: float = Form(),
    weight_kg: float = Form(),
    gender: str = Form("male"),
    goal: str = Form("maintain"),
    days: list[str] = Form(default=[]),
):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    workout_days_str = ",".join(days) if days else "Mon,Wed,Fri"
    users_repo.uprav_profil(db, user["id"], height_cm, weight_kg, gender, goal, workout_days_str)
    return RedirectResponse("/profile?ulozeno=1", status_code=303)


@router.get("/templates", response_class=HTMLResponse)
def sablony_stranka(request: Request, db: Db, user: MaybeUser, zkopirovano: int = 0):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    moje = tpl_repo.uzivatelovy_sablony(db, user["id"])
    for s in moje:
        s["cviky"] = tpl_repo.cviky_v_sablone(db, s["id"])

    systemove = tpl_repo.systemove_sablony(db)
    for s in systemove:
        s["cviky"] = tpl_repo.cviky_v_sablone(db, s["id"])

    return templates.TemplateResponse(
        request,
        "templates_list.html",
        {
            "user": user,
            "moje_sablony": moje,
            "systemove_sablony": systemove,
            "zkopirovano": bool(zkopirovano),
        },
    )


@router.post("/templates/{template_id}/copy")
def zkopirovat_sablonu_akce(template_id: int, db: Db, user: MaybeUser):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    tpl_repo.zkopiruj_sablonu(db, template_id, user["id"])
    return RedirectResponse("/templates?zkopirovano=1", status_code=303)
