from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from app.dependencies import Db, MaybeUser
from app.repositories import workouts as workouts_repo

router = APIRouter(prefix="/workouts", tags=["Tréninky"])
templates = Jinja2Templates(directory=Path(__file__).resolve().parent.parent / "templates")


@router.post("/start/{template_id}")
def spust_trenink(template_id: int, db: Db, user: MaybeUser):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    log_id = workouts_repo.zaloz_trenink_ze_sablony(db, user["id"], template_id)
    return RedirectResponse(f"/workouts/active/{log_id}?step=0", status_code=303)


@router.get("/active/{log_id}", response_class=HTMLResponse)
def aktivni_trenink(
    request: Request,
    log_id: int,
    db: Db,
    user: MaybeUser,
    step: int = 0,
    rest: int = 0,
):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    trenink = workouts_repo.detail_treninku(db, log_id, user["id"])
    if trenink is None:
        return RedirectResponse("/dashboard", status_code=303)

    if trenink["status"] == "completed":
        return RedirectResponse(f"/workouts/summary/{log_id}", status_code=303)

    bloky_cviku = workouts_repo.serie_v_treninku(db, log_id, user["id"])
    pocet_cviku = len(bloky_cviku)

    if pocet_cviku == 0:
        aktualni_step = 0
        aktualni_blok = None
    else:
        aktualni_step = max(0, min(step, pocet_cviku - 1))
        aktualni_blok = bloky_cviku[aktualni_step]

    return templates.TemplateResponse(
        request,
        "workout_active.html",
        {
            "user": user,
            "trenink": trenink,
            "bloky_cviku": bloky_cviku,
            "aktualni_blok": aktualni_blok,
            "step": aktualni_step,
            "pocet_cviku": pocet_cviku,
            "spustit_odpocet": bool(rest),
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
    start_rest: Optional[str] = Form(default=None),
):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    splneno = 1 if is_completed is not None else 0
    workouts_repo.uloz_serii(db, set_id, user["id"], weight_kg, reps, splneno)

    rest_param = "&rest=1" if (splneno == 1 and start_rest is not None) else ""
    return RedirectResponse(f"/workouts/active/{log_id}?step={step}{rest_param}", status_code=303)


@router.post("/active/{log_id}/add-set/{exercise_id}")
def pridej_serii(
    log_id: int,
    exercise_id: int,
    db: Db,
    user: MaybeUser,
    step: int = Form(default=0),
):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    workouts_repo.pridej_serii_ke_cviku(db, log_id, exercise_id, user["id"])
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

    workouts_repo.dokonci_trenink(db, log_id, user["id"], note)
    return RedirectResponse(f"/workouts/summary/{log_id}", status_code=303)


@router.get("/summary/{log_id}", response_class=HTMLResponse)
def souhrn_treninku(request: Request, log_id: int, db: Db, user: MaybeUser):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    trenink = workouts_repo.detail_treninku(db, log_id, user["id"])
    if trenink is None:
        return RedirectResponse("/dashboard", status_code=303)

    bloky_cviku = workouts_repo.serie_v_treninku(db, log_id, user["id"])
    return templates.TemplateResponse(
        request,
        "workout_summary.html",
        {
            "user": user,
            "trenink": trenink,
            "bloky_cviku": bloky_cviku,
        },
    )
