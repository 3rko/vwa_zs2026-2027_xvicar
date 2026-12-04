from pathlib import Path
from typing import Optional
from urllib.parse import quote_plus
from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from app.dependencies import AdminUser, Db
from app.repositories import exercises as exercises_repo
from app.repositories import roles as roles_repo

router = APIRouter(prefix="/admin", tags=["Administrace"])
templates = Jinja2Templates(directory=Path(__file__).resolve().parent.parent / "templates")


@router.get("", response_class=HTMLResponse)
def admin_prehled(
    request: Request,
    db: Db,
    user: AdminUser,
    zprava: Optional[str] = None,
    chyba: Optional[str] = None,
    author: str = "ALL",
    muscle_group: str = "ALL",
    q: str = "",
):
    uzivatele = roles_repo.seznam_uzivatelu_s_rolemi(db)
    cviky = exercises_repo.vsechny_cviky(
        db=db,
        svalova_partie=muscle_group,
        user_id=int(user["id"]),
        is_admin=True,
        author_filter=author,
        search=q,
    )

    return templates.TemplateResponse(
        request,
        "admin.html",
        {
            "user": user,
            "uzivatele": uzivatele,
            "cviky": cviky,
            "zprava": zprava,
            "chyba": chyba,
            "filtr_autor": author,
            "filtr_partie": muscle_group,
            "filtr_q": q,
        },
    )


@router.post("/exercises")
def admin_pridej_cvik(
    db: Db,
    user: AdminUser,
    name: str = Form(),
    muscle_group: str = Form(),
    description: str = Form(default=""),
    equipment_type: str = Form(default="barbell"),
):
    if len(name.strip()) < 2:
        return RedirectResponse(f"/admin?chyba={quote_plus('Název cviku musí mít alespoň 2 znaky.')}", status_code=303)

    exercises_repo.vytvor_cvik(
        db=db,
        name=name,
        muscle_group=muscle_group,
        description=description,
        is_weighted=0 if equipment_type == "bodyweight" else 1,
        equipment_type=equipment_type,
        is_global=1,
        created_by_user_id=int(user["id"]),
    )
    return RedirectResponse(f"/admin?zprava={quote_plus('Nový globální cvik byl přidán do katalogu.')}", status_code=303)


@router.post("/exercises/{exercise_id}/update")
def admin_uprav_cvik(
    exercise_id: int,
    db: Db,
    user: AdminUser,
    name: str = Form(),
    muscle_group: str = Form(),
    description: str = Form(default=""),
    equipment_type: str = Form(default="barbell"),
    is_global: Optional[str] = Form(default=None),
):
    global_val = 1 if is_global == "1" else (0 if is_global == "0" else None)
    ok = exercises_repo.uprav_cvik(
        db=db,
        exercise_id=exercise_id,
        name=name,
        muscle_group=muscle_group,
        description=description,
        equipment_type=equipment_type,
        is_global=global_val,
    )
    if not ok:
        return RedirectResponse(f"/admin?chyba={quote_plus('Nepodařilo se upravit cvik.')}", status_code=303)
    return RedirectResponse(f"/admin?zprava={quote_plus('Cvik byl upraven.')}", status_code=303)


@router.post("/exercises/{exercise_id}/delete")
def admin_smaz_cvik(
    exercise_id: int,
    db: Db,
    user: AdminUser,
):
    ok, hlaska = exercises_repo.smaz_cvik(db, exercise_id)
    if not ok:
        return RedirectResponse(f"/admin?chyba={quote_plus(hlaska)}", status_code=303)
    return RedirectResponse(f"/admin?zprava={quote_plus(hlaska)}", status_code=303)


@router.post("/users/{target_user_id}/role/add")
def admin_pridej_roli(
    target_user_id: int,
    db: Db,
    user: AdminUser,
    role_code: str = Form(),
):
    if role_code not in ("athlete", "admin"):
        return RedirectResponse(f"/admin?chyba={quote_plus('Neplatný kód role.')}", status_code=303)

    ok, zprava_text = roles_repo.pridej_roli_v_case(db, target_user_id, role_code)
    if not ok:
        return RedirectResponse(f"/admin?chyba={quote_plus(zprava_text)}", status_code=303)

    return RedirectResponse(f"/admin?zprava={quote_plus(zprava_text)}", status_code=303)


@router.post("/users/{target_user_id}/role")
def admin_pridej_roli_alias(
    target_user_id: int,
    db: Db,
    user: AdminUser,
    role_code: str = Form(),
):
    return admin_pridej_roli(target_user_id=target_user_id, db=db, user=user, role_code=role_code)


@router.post("/users/{target_user_id}/role/remove")
def admin_odeber_roli(
    target_user_id: int,
    db: Db,
    user: AdminUser,
    role_code: str = Form(),
):
    if role_code not in ("athlete", "admin"):
        return RedirectResponse(f"/admin?chyba={quote_plus('Neplatný kód role.')}", status_code=303)

    ok, zprava_text = roles_repo.odeber_roli_v_case(db, target_user_id, role_code)
    if not ok:
        return RedirectResponse(f"/admin?chyba={quote_plus(zprava_text)}", status_code=303)

    return RedirectResponse(f"/admin?zprava={quote_plus('Role byla odebrána.')}", status_code=303)
