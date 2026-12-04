from datetime import datetime
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from app.dependencies import Db, MaybeUser
from app.repositories import exercises as exercises_repo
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


def _je_admin(user: Optional[dict]) -> bool:
    return bool(user and "admin" in user.get("roles", []))


def _muze_upravovat_sablonu(sablona: Optional[dict], user: dict) -> bool:
    """Uživatel může upravovat své šablony, nebo systémové šablony pokud má roli admin."""
    if sablona is None:
        return False
    if sablona["user_id"] == user["id"]:
        return True
    if sablona["user_id"] is None and _je_admin(user):
        return True
    return False


def _edit_redirect_url(
    template_id: int,
    from_workout: Optional[int] = None,
    step: int = 0,
    ulozeno: Optional[int] = None,
    chyba: Optional[str] = None,
) -> str:
    params: list[str] = []
    if from_workout is not None:
        params.append(f"from_workout={from_workout}")
        params.append(f"step={max(0, step)}")
    if ulozeno is not None:
        params.append(f"ulozeno={ulozeno}")
    if chyba:
        params.append(f"chyba={chyba}")
    query = f"?{'&'.join(params)}" if params else ""
    return f"/templates/{template_id}/edit{query}"


def spocitej_makra(user: dict) -> Optional[dict]:
    """Vypočítá TDEE a rozpad maker (B/S/T) podle tělesných parametrů uživatele."""
    vaha = user.get("weight_kg")
    vyska = user.get("height_cm")
    if not vaha or not vyska:
        return None

    if user.get("gender") == "female":
        bmr = 10 * vaha + 6.25 * vyska - 5 * 25 - 161
    else:
        bmr = 10 * vaha + 6.25 * vyska - 5 * 25 + 5

    tdee = bmr * 1.55
    cil = user.get("goal") or "maintain"
    if cil == "bulk":
        kalorie = round(tdee + 300)
    elif cil == "cut":
        kalorie = round(tdee - 400)
    else:
        kalorie = round(tdee)

    bilkoviny = round(vaha * 2.0)
    tuky = round(vaha * 0.9)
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

    dnes_kod = datetime.now().strftime("%a")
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


@router.get("/exercises", response_class=HTMLResponse)
def katalog_cviku_stranka(
    request: Request,
    db: Db,
    user: MaybeUser,
    muscle_group: Optional[str] = None,
):
    cviky = exercises_repo.vsechny_cviky(
        db=db,
        svalova_partie=muscle_group,
        user_id=user["id"] if user else None,
        is_admin=_je_admin(user),
    )
    return templates.TemplateResponse(
        request,
        "exercises_public.html",
        {
            "user": user,
            "cviky": cviky,
            "vybrana_partie": muscle_group or "ALL",
        },
    )


@router.get("/templates", response_class=HTMLResponse)
def sablony_stranka(request: Request, db: Db, user: MaybeUser, zkopirovano: int = 0, vytvoreno: int = 0):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    moje = tpl_repo.uzivatelovy_sablony(db, user["id"])
    for s in moje:
        s["cviky"] = tpl_repo.cviky_v_sablone(db, s["id"])
        s["muze_upravit"] = True

    systemove = tpl_repo.systemove_sablony(db)
    admin_flag = _je_admin(user)
    for s in systemove:
        s["cviky"] = tpl_repo.cviky_v_sablone(db, s["id"])
        s["muze_upravit"] = admin_flag

    return templates.TemplateResponse(
        request,
        "templates_list.html",
        {
            "user": user,
            "moje_sablony": moje,
            "systemove_sablony": systemove,
            "zkopirovano": bool(zkopirovano),
            "vytvoreno": bool(vytvoreno),
        },
    )


@router.post("/templates/create")
def vytvorit_sablonu_akce(
    db: Db,
    user: MaybeUser,
    name: str = Form(),
    description: str = Form(default=""),
    focus: str = Form(default="Full Body"),
    rest_seconds: int = Form(default=90),
):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    if len(name.strip()) < 2:
        return RedirectResponse("/templates", status_code=303)

    nova_id = tpl_repo.vytvor_sablonu(db, user["id"], name, description, focus, rest_seconds)
    return RedirectResponse(f"/templates/{nova_id}/edit?ulozeno=1", status_code=303)


@router.post("/templates/{template_id}/copy")
def zkopirovat_sablonu_akce(template_id: int, db: Db, user: MaybeUser):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    tpl_repo.zkopiruj_sablonu(db, template_id, user["id"])
    return RedirectResponse("/templates?zkopirovano=1", status_code=303)


@router.get("/templates/{template_id}/edit", response_class=HTMLResponse)
def nastaveni_sablony_stranka(
    request: Request,
    template_id: int,
    db: Db,
    user: MaybeUser,
    from_workout: Optional[int] = None,
    step: int = 0,
    ulozeno: int = 0,
    chyba: Optional[str] = None,
):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    sablona = tpl_repo.podle_id(db, template_id)
    if not _muze_upravovat_sablonu(sablona, user):
        return RedirectResponse("/templates", status_code=303)

    cviky_v_planu = tpl_repo.cviky_v_sablone(db, template_id)
    katalog_cviku = exercises_repo.vsechny_cviky(
        db=db,
        user_id=user["id"],
        is_admin=_je_admin(user),
    )

    return templates.TemplateResponse(
        request,
        "template_edit.html",
        {
            "user": user,
            "sablona": sablona,
            "cviky_v_planu": cviky_v_planu,
            "katalog_cviku": katalog_cviku,
            "from_workout": from_workout,
            "return_step": step,
            "ulozeno": bool(ulozeno),
            "chyba": chyba,
        },
    )


@router.post("/templates/{template_id}/edit")
def ulozit_nastaveni_sablony(
    template_id: int,
    db: Db,
    user: MaybeUser,
    name: str = Form(),
    description: str = Form(default=""),
    focus: str = Form(default="Full Body"),
    rest_seconds: int = Form(default=90),
    from_workout: Optional[int] = Form(default=None),
    step: int = Form(default=0),
):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    sablona = tpl_repo.podle_id(db, template_id)
    if not _muze_upravovat_sablonu(sablona, user):
        return RedirectResponse("/templates", status_code=303)

    if len(name.strip()) < 2:
        return RedirectResponse(
            _edit_redirect_url(template_id, from_workout, step, chyba="Nazev+musi+mit+alespon+2+znaky"),
            status_code=303,
        )

    tpl_repo.uprav_sablonu(db, template_id, name, description, focus, rest_seconds)
    return RedirectResponse(_edit_redirect_url(template_id, from_workout, step, ulozeno=1), status_code=303)


@router.post("/templates/{template_id}/exercises/bulk-save")
async def ulozit_cviky_sablony_hromadne(
    request: Request,
    template_id: int,
    db: Db,
    user: MaybeUser,
):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    sablona = tpl_repo.podle_id(db, template_id)
    if not _muze_upravovat_sablonu(sablona, user):
        return RedirectResponse("/templates", status_code=303)

    form = await request.form()
    from_workout_raw = form.get("from_workout")
    from_workout = int(from_workout_raw) if str(from_workout_raw or "").isdigit() else None
    step_raw = form.get("step")
    step = int(step_raw) if str(step_raw or "").isdigit() else 0

    item_ids = form.getlist("item_id")
    sets_list = form.getlist("target_sets")
    reps_list = form.getlist("target_reps")
    weights_list = form.getlist("target_weight_kg")

    polozky_data: list[tuple[int, int, str, float]] = []
    for idx, item_id in enumerate(item_ids):
        if not str(item_id).isdigit():
            continue
        t_sets = int(sets_list[idx]) if idx < len(sets_list) and str(sets_list[idx]).isdigit() else 3
        t_reps = str(reps_list[idx]).strip() if idx < len(reps_list) else "8-12"
        raw_weight = str(weights_list[idx]).replace(",", ".").strip() if idx < len(weights_list) else "0"
        try:
            t_weight = float(raw_weight)
        except (ValueError, TypeError):
            t_weight = 0.0
        polozky_data.append((int(item_id), t_sets, t_reps, t_weight))

    tpl_repo.uloz_vsechny_polozky_sablony(db, template_id, polozky_data)
    db.commit()
    return RedirectResponse(_edit_redirect_url(template_id, from_workout, step, ulozeno=1), status_code=303)


@router.post("/templates/{template_id}/exercises/add")
def pridat_cvik_do_sablony_akce(
    template_id: int,
    db: Db,
    user: MaybeUser,
    exercise_id: int = Form(),
    target_sets: int = Form(default=3),
    target_reps: str = Form(default="8-12"),
    target_weight_kg: float = Form(default=0.0),
    from_workout: Optional[int] = Form(default=None),
    step: int = Form(default=0),
):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    sablona = tpl_repo.podle_id(db, template_id)
    if not _muze_upravovat_sablonu(sablona, user):
        return RedirectResponse("/templates", status_code=303)

    tpl_repo.pridej_cvik_do_sablony(db, template_id, exercise_id, target_sets, target_reps, target_weight_kg)
    db.commit()
    return RedirectResponse(_edit_redirect_url(template_id, from_workout, step, ulozeno=1), status_code=303)


@router.post("/templates/{template_id}/exercises/{item_id}/update")
def upravit_cvik_v_sablone_akce(
    template_id: int,
    item_id: int,
    db: Db,
    user: MaybeUser,
    target_sets: int = Form(),
    target_reps: str = Form(),
    target_weight_kg: float = Form(default=0.0),
    from_workout: Optional[int] = Form(default=None),
    step: int = Form(default=0),
):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    sablona = tpl_repo.podle_id(db, template_id)
    if not _muze_upravovat_sablonu(sablona, user):
        return RedirectResponse("/templates", status_code=303)

    tpl_repo.uprav_polozku_sablony(db, item_id, template_id, target_sets, target_reps, target_weight_kg)
    db.commit()
    return RedirectResponse(_edit_redirect_url(template_id, from_workout, step, ulozeno=1), status_code=303)


@router.post("/templates/{template_id}/exercises/{item_id}/move")
def posunout_cvik_v_sablone_akce(
    template_id: int,
    item_id: int,
    db: Db,
    user: MaybeUser,
    direction: str = Form(),
    from_workout: Optional[int] = Form(default=None),
    step: int = Form(default=0),
):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    sablona = tpl_repo.podle_id(db, template_id)
    if not _muze_upravovat_sablonu(sablona, user):
        return RedirectResponse("/templates", status_code=303)

    if direction in ("up", "down"):
        tpl_repo.posun_polozku_sablony(db, item_id, template_id, direction)
    db.commit()
    return RedirectResponse(_edit_redirect_url(template_id, from_workout, step, ulozeno=1), status_code=303)


@router.post("/templates/{template_id}/exercises/{item_id}/delete")
def odebrat_cvik_ze_sablony_akce(
    template_id: int,
    item_id: int,
    db: Db,
    user: MaybeUser,
    from_workout: Optional[int] = Form(default=None),
    step: int = Form(default=0),
):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    sablona = tpl_repo.podle_id(db, template_id)
    if not _muze_upravovat_sablonu(sablona, user):
        return RedirectResponse("/templates", status_code=303)

    tpl_repo.odeber_polozku_sablony(db, item_id, template_id)
    db.commit()
    return RedirectResponse(_edit_redirect_url(template_id, from_workout, step, ulozeno=1), status_code=303)


@router.post("/templates/{template_id}/catalog/create")
def vytvorit_novy_cvik_a_pridat(
    template_id: int,
    db: Db,
    user: MaybeUser,
    name: str = Form(),
    muscle_group: str = Form(),
    description: str = Form(default=""),
    equipment_type: str = Form(default="barbell"),
    target_sets: int = Form(default=3),
    target_reps: str = Form(default="8-12"),
    target_weight_kg: float = Form(default=0.0),
    from_workout: Optional[int] = Form(default=None),
    step: int = Form(default=0),
):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    sablona = tpl_repo.podle_id(db, template_id)
    if not _muze_upravovat_sablonu(sablona, user):
        return RedirectResponse("/templates", status_code=303)

    if len(name.strip()) >= 2 and muscle_group.strip():
        # Běžný uživatel vytváří vždy jen svůj soukromý cvik (is_global = 0),
        # globální katalog (is_global = 1) spravuje pouze admin.
        je_admin = _je_admin(user)
        novy_cvik = exercises_repo.vytvor_cvik(
            db=db,
            name=name,
            muscle_group=muscle_group,
            description=description,
            is_weighted=0 if equipment_type == "bodyweight" else 1,
            equipment_type=equipment_type,
            is_global=1 if je_admin else 0,
            created_by_user_id=user["id"],
        )
        tpl_repo.pridej_cvik_do_sablony(
            db=db,
            template_id=template_id,
            exercise_id=novy_cvik["id"],
            target_sets=target_sets,
            target_reps=target_reps,
            target_weight_kg=target_weight_kg,
        )
        db.commit()

    return RedirectResponse(_edit_redirect_url(template_id, from_workout, step, ulozeno=1), status_code=303)
