from pathlib import Path
from typing import Optional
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
):
    uzivatele = roles_repo.seznam_uzivatelu_s_rolemi(db)
    cviky = exercises_repo.vsechny_cviky(db)

    return templates.TemplateResponse(
        request,
        "admin.html",
        {
            "user": user,
            "uzivatele": uzivatele,
            "cviky": cviky,
            "zprava": zprava,
            "chyba": chyba,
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
        return RedirectResponse("/admin?chyba=Nazev+cviku+musi+mit+alespon+2+znaky.", status_code=303)

    exercises_repo.vytvor_cvik(
        db=db,
        name=name,
        muscle_group=muscle_group,
        description=description,
        is_weighted=0 if equipment_type == "bodyweight" else 1,
        equipment_type=equipment_type,
    )
    return RedirectResponse("/admin?zprava=Novy+cvik+byl+pridan+do+katalogu.", status_code=303)


@router.post("/users/{target_user_id}/role")
def admin_zmen_roli(
    target_user_id: int,
    db: Db,
    user: AdminUser,
    role_code: str = Form(),
):
    if role_code not in ("athlete", "admin"):
        return RedirectResponse("/admin?chyba=Neplatny+kod+role.", status_code=303)

    ok = roles_repo.zmen_roli_v_case(db, target_user_id, role_code)
    if not ok:
        return RedirectResponse("/admin?chyba=Uzivatel+nebyl+nalezen.", status_code=303)

    return RedirectResponse("/admin?zprava=Role+uzivatele+byla+aktualizovana.", status_code=303)

@router.post("/users/{target_user_id}/role/remove")
def admin_odeber_roli(
    target_user_id: int,
    db: Db,
    user: AdminUser,
    role_code: str = Form(),
):
    if role_code not in ("athlete", "admin"):
        return RedirectResponse("/admin?chyba=Neplatny+kod+role.", status_code=303)

    ok, zprava_text = roles_repo.odeber_roli_v_case(db, target_user_id, role_code)
    if not ok:
        return RedirectResponse(f"/admin?chyba={zprava_text}", status_code=303)

    return RedirectResponse("/admin?zprava=Role+byla+odebrana.", status_code=303)

@router.post("/users/{target_user_id}/role/remove")
def admin_odeber_roli(
    target_user_id: int,
    db: Db,
    user: AdminUser,
    role_code: str = Form(),
):
    if role_code not in ("athlete", "admin"):
        return RedirectResponse("/admin?chyba=Neplatny+kod+role.", status_code=303)

    ok, zprava_text = roles_repo.odeber_roli_v_case(db, target_user_id, role_code)
    if not ok:
        return RedirectResponse(f"/admin?chyba={zprava_text}", status_code=303)

    return RedirectResponse("/admin?zprava=Role+byla+odebrana.", status_code=303)
