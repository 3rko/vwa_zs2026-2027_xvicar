from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from app.dependencies import Db, MaybeUser
from app.repositories import exercises as exercises_repo
from app.repositories import workouts as workouts_repo

router = APIRouter(prefix="/workouts", tags=["Tréninky"])
templates = Jinja2Templates(directory=Path(__file__).resolve().parent.parent / "templates")


def _uid(user: dict) -> int:
    return int(user["id"])


@router.post("/start/{template_id}")
def spust_trenink(template_id: int, db: Db, user: MaybeUser):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    log_id = workouts_repo.zaloz_trenink_ze_sablony(db, _uid(user), template_id)
    if not log_id:
        return RedirectResponse("/templates", status_code=303)
    return RedirectResponse(f"/workouts/active/{log_id}?step=0", status_code=303)


@router.get("/active/{log_id}", response_class=HTMLResponse)
def aktivni_trenink(
    request: Request,
    log_id: int,
    db: Db,
    user: MaybeUser,
    step: int = 0,
    rest: int = 0,
    sync_template: int = 0,
):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    uid = _uid(user)
    if sync_template and hasattr(workouts_repo, "synchronizuj_trenink_se_sablonou"):
        workouts_repo.synchronizuj_trenink_se_sablonou(db, log_id, uid)

    trenink = workouts_repo.detail_treninku(db, log_id, uid)
    if trenink is None:
        return RedirectResponse("/dashboard", status_code=303)

    if trenink["status"] == "completed":
        return RedirectResponse(f"/workouts/summary/{log_id}", status_code=303)

    bloky_cviku = workouts_repo.serie_v_treninku(db, log_id, uid)
    pocet_cviku = len(bloky_cviku)

    if pocet_cviku == 0:
        aktualni_step = 0
        aktualni_blok = None
        dalsi_blok = None
        aktualni_serie = None
        aktualni_set_idx = 0
        celkem_setu = 0
        zbyle_sety = 0
    else:
        aktualni_step = max(0, min(step, pocet_cviku - 1))
        aktualni_blok = bloky_cviku[aktualni_step]
        dalsi_blok = bloky_cviku[aktualni_step + 1] if (aktualni_step + 1) < pocet_cviku else None

        serie_list = aktualni_blok.get("serie") or []
        celkem_setu = len(serie_list)
        nesplnene_idx = next((i for i, s in enumerate(serie_list) if not s.get("is_completed")), None)
        aktualni_set_idx = nesplnene_idx if nesplnene_idx is not None else max(0, celkem_setu - 1)
        aktualni_serie = serie_list[aktualni_set_idx] if celkem_setu > 0 else None
        zbyle_sety = sum(1 for s in serie_list if not s.get("is_completed"))

    katalog_cviku = (
        exercises_repo.vsechny_cviky(
            db=db,
            user_id=uid,
            is_admin="admin" in (user.get("roles") or []),
        )
        if hasattr(exercises_repo, "vsechny_cviky")
        else []
    )

    return templates.TemplateResponse(
        request,
        "workout_active.html",
        {
            "user": user,
            "trenink": trenink,
            "bloky_cviku": bloky_cviku,
            "aktualni_blok": aktualni_blok,
            "dalsi_blok": dalsi_blok,
            "aktualni_serie": aktualni_serie,
            "aktualni_set_idx": aktualni_set_idx,
            "celkem_setu": celkem_setu,
            "zbyle_sety": zbyle_sety,
            "step": aktualni_step,
            "pocet_cviku": pocet_cviku,
            "spustit_odpocet": bool(rest),
            "katalog_cviku": katalog_cviku,
        },
    )


@router.post("/active/{log_id}/set/{set_id}")
def uloz_stav_serie(
    log_id: int,
    set_id: int,
    db: Db,
    user: MaybeUser,
    weight_kg: float = Form(0),
    reps: int = Form(0),
    is_completed: Optional[str] = Form(default=None),
    step: int = Form(default=0),
    smer: Optional[str] = Form(default=None),
    start_rest: Optional[str] = Form(default=None),
):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    uid = _uid(user)
    splneno = 1 if (is_completed is not None or smer == "next") else 0
    workouts_repo.uloz_serii(db, set_id, uid, weight_kg, reps, splneno)

    bloky_cviku = workouts_repo.serie_v_treninku(db, log_id, uid)
    pocet_cviku = len(bloky_cviku)
    cil_step = max(0, min(step, pocet_cviku - 1)) if pocet_cviku > 0 else 0

    if smer == "prev":
        cil_step = max(0, cil_step - 1)
        return RedirectResponse(f"/workouts/active/{log_id}?step={cil_step}", status_code=303)

    if smer == "next" and pocet_cviku > 0:
        blok = bloky_cviku[cil_step]
        ma_dalsi_set = any(not s.get("is_completed") for s in (blok.get("serie") or []))
        if not ma_dalsi_set and (cil_step + 1) < pocet_cviku:
            cil_step += 1
        return RedirectResponse(f"/workouts/active/{log_id}?step={cil_step}&rest=1", status_code=303)

    rest_param = "&rest=1" if (splneno == 1 and start_rest is not None) else ""
    return RedirectResponse(f"/workouts/active/{log_id}?step={cil_step}{rest_param}", status_code=303)


@router.post("/active/{log_id}/add-set/{exercise_id}")
def pridej_serii(
    log_id: int,
    exercise_id: int,
    db: Db,
    user: MaybeUser,
    step: int = Form(default=0),
    stay_rest: Optional[str] = Form(default=None),
):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    workouts_repo.pridej_serii_ke_cviku(db, log_id, exercise_id, _uid(user))
    rest_param = "&rest=1" if stay_rest is not None else ""
    return RedirectResponse(f"/workouts/active/{log_id}?step={step}{rest_param}", status_code=303)


@router.post("/active/{log_id}/skip-exercise")
def preskoc_cvik(
    log_id: int,
    db: Db,
    user: MaybeUser,
    target_step: int = Form(default=0),
):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    bloky_cviku = workouts_repo.serie_v_treninku(db, log_id, _uid(user))
    pocet = len(bloky_cviku)
    safe_step = max(0, min(target_step, pocet - 1)) if pocet > 0 else 0
    return RedirectResponse(f"/workouts/active/{log_id}?step={safe_step}", status_code=303)


@router.post("/active/{log_id}/add-exercise")
def pridej_neplanovany_cvik(
    log_id: int,
    db: Db,
    user: MaybeUser,
    exercise_id: int = Form(),
    sets_count: int = Form(default=3),
    reps: int = Form(default=10),
    weight_kg: float = Form(default=0.0),
    step: int = Form(default=0),
):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    if hasattr(workouts_repo, "pridej_cvik_do_treninku"):
        workouts_repo.pridej_cvik_do_treninku(
            db=db,
            log_id=log_id,
            exercise_id=exercise_id,
            user_id=_uid(user),
            sets_count=sets_count,
        )
    return RedirectResponse(f"/workouts/active/{log_id}?step={step}", status_code=303)


@router.post("/active/{log_id}/finish")
def ukonci_trenink(
    log_id: int,
    db: Db,
    user: MaybeUser,
    note: str = Form(default=""),
):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    workouts_repo.dokonci_trenink(db, log_id, _uid(user), note)
    return RedirectResponse(f"/workouts/summary/{log_id}", status_code=303)


@router.get("/summary/{log_id}", response_class=HTMLResponse)
def souhrn_treninku(request: Request, log_id: int, db: Db, user: MaybeUser):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    uid = _uid(user)
    trenink = workouts_repo.detail_treninku(db, log_id, uid)
    if trenink is None:
        return RedirectResponse("/dashboard", status_code=303)

    bloky_cviku = workouts_repo.serie_v_treninku(db, log_id, uid)
    return templates.TemplateResponse(
        request,
        "workout_summary.html",
        {
            "user": user,
            "trenink": trenink,
            "bloky_cviku": bloky_cviku,
        },
    )
