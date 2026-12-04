from pathlib import Path
from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from app.dependencies import Db, MaybeUser
from app.repositories import exercises as exercises_repo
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
    sync_template: int = 0,
):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    trenink = workouts_repo.detail_treninku(db, log_id, user["id"])
    if trenink is None:
        return RedirectResponse("/dashboard", status_code=303)

    if trenink["status"] == "completed":
        return RedirectResponse(f"/workouts/summary/{log_id}", status_code=303)

    if sync_template:
        workouts_repo.synchronizuj_trenink_se_sablonou(db, log_id, user["id"])
        trenink = workouts_repo.detail_treninku(db, log_id, user["id"])

    bloky_cviku = workouts_repo.serie_v_treninku(db, log_id, user["id"])
    katalog_cviku = exercises_repo.vsechny_cviky(db)
    pocet_cviku = len(bloky_cviku)

    if pocet_cviku == 0:
        aktualni_step = 0
        aktualni_blok = None
        aktualni_serie = None
        aktualni_set_idx = 0
        zbyle_sety = 0
        celkem_setu = 0
        dalsi_blok = None
    else:
        aktualni_step = max(0, min(step, pocet_cviku - 1))
        aktualni_blok = bloky_cviku[aktualni_step]
        serie_list = aktualni_blok["serie"]
        celkem_setu = len(serie_list)

        nesplnene_idx = [i for i, s in enumerate(serie_list) if not s["is_completed"]]
        aktualni_set_idx = nesplnene_idx[0] if nesplnene_idx else max(0, celkem_setu - 1)
        aktualni_serie = serie_list[aktualni_set_idx] if serie_list else None
        zbyle_sety = len(nesplnene_idx)

        if zbyle_sety > 0:
            dalsi_blok = aktualni_blok
        elif aktualni_step + 1 < pocet_cviku:
            dalsi_blok = bloky_cviku[aktualni_step + 1]
        else:
            dalsi_blok = aktualni_blok

    return templates.TemplateResponse(
        request,
        "workout_active.html",
        {
            "user": user,
            "trenink": trenink,
            "bloky_cviku": bloky_cviku,
            "katalog_cviku": katalog_cviku,
            "aktualni_blok": aktualni_blok,
            "aktualni_serie": aktualni_serie,
            "aktualni_set_idx": aktualni_set_idx,
            "zbyle_sety": zbyle_sety,
            "celkem_setu": celkem_setu,
            "dalsi_blok": dalsi_blok,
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
    step: int = Form(default=0),
    smer: str = Form(default="next"),
):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    bloky = workouts_repo.serie_v_treninku(db, log_id, user["id"])
    pocet_cviku = len(bloky)
    aktualni_step = max(0, min(step, max(0, pocet_cviku - 1)))

    if smer == "prev":
        workouts_repo.uloz_serii(db, set_id, user["id"], weight_kg, reps, 0)
        if pocet_cviku > 0:
            serie_list = bloky[aktualni_step]["serie"]
            idx = next((i for i, s in enumerate(serie_list) if s["id"] == set_id), 0)
            if idx > 0:
                predchozi = serie_list[idx - 1]
                workouts_repo.uloz_serii(
                    db, predchozi["id"], user["id"], predchozi["weight_kg"], predchozi["reps"], 0
                )
                return RedirectResponse(f"/workouts/active/{log_id}?step={aktualni_step}", status_code=303)
            if aktualni_step > 0:
                return RedirectResponse(f"/workouts/active/{log_id}?step={aktualni_step - 1}", status_code=303)
        return RedirectResponse(f"/workouts/active/{log_id}?step={aktualni_step}", status_code=303)

    workouts_repo.uloz_serii(db, set_id, user["id"], weight_kg, reps, 1)

    if pocet_cviku > 0:
        serie_list = bloky[aktualni_step]["serie"]
        zbyva_v_cviku = any(
            (s["id"] != set_id and not s["is_completed"]) for s in serie_list
        )
        if not zbyva_v_cviku and aktualni_step + 1 < pocet_cviku:
            return RedirectResponse(
                f"/workouts/active/{log_id}?step={aktualni_step + 1}&rest=1",
                status_code=303,
            )

    return RedirectResponse(f"/workouts/active/{log_id}?step={aktualni_step}&rest=1", status_code=303)


@router.post("/active/{log_id}/add-set/{exercise_id}")
def pridej_serii(
    log_id: int,
    exercise_id: int,
    db: Db,
    user: MaybeUser,
    step: int = Form(default=0),
    stay_rest: int = Form(default=0),
):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    workouts_repo.pridej_serii_ke_cviku(db, log_id, exercise_id, user["id"])
    rest_param = "&rest=1" if stay_rest else ""
    return RedirectResponse(f"/workouts/active/{log_id}?step={step}{rest_param}", status_code=303)


@router.post("/active/{log_id}/skip-exercise")
def preskoc_cvik(
    log_id: int,
    db: Db,
    user: MaybeUser,
    step: int = Form(default=0),
):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    bloky = workouts_repo.serie_v_treninku(db, log_id, user["id"])
    dalsi_step = min(step + 1, max(0, len(bloky) - 1))
    return RedirectResponse(f"/workouts/active/{log_id}?step={dalsi_step}", status_code=303)


@router.post("/active/{log_id}/add-exercise")
def pridej_cvik_do_treninku_akce(
    log_id: int,
    db: Db,
    user: MaybeUser,
    exercise_id: int = Form(),
    sets_count: int = Form(default=3),
):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)

    workouts_repo.pridej_cvik_do_treninku(db, log_id, exercise_id, user["id"], sets_count)
    bloky = workouts_repo.serie_v_treninku(db, log_id, user["id"])
    posledni_idx = max(0, len(bloky) - 1)
    return RedirectResponse(f"/workouts/active/{log_id}?step={posledni_idx}", status_code=303)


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
