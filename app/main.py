from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from app.database import init_db
from app.dependencies import MaybeUser
from app.routers import auth


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Repify", version="1.0.0", lifespan=lifespan)

BASE_DIR = Path(__file__).resolve().parent
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")

# Zapojení routerů
app.include_router(auth.router)


@app.get("/", response_class=HTMLResponse)
def index(request: Request, user: MaybeUser):
    return templates.TemplateResponse(request, "index.html", {"user": user})


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard_temp(request: Request, user: MaybeUser):
    if user is None:
        return RedirectResponse("/auth/login", status_code=303)
    return HTMLResponse(
        f"<h1>Vítej na Dashboardu, {user['username']}!</h1>"
        f"<p>Tvé aktivní role: {user['roles']} | Tvůj Friend Code: <strong>{user['friend_code']}</strong></p>"
        f"<p><a href='/'>Zpět na úvod</a></p>"
    )
