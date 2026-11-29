from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from app.database import init_db
from app.dependencies import MaybeUser
from app.routers import admin, auth, pages, workouts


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
app.include_router(pages.router)
app.include_router(workouts.router)
app.include_router(admin.router)


@app.get("/", response_class=HTMLResponse)
def index(request: Request, user: MaybeUser):
    return templates.TemplateResponse(request, "index.html", {"user": user})
