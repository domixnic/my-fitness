import base64
import os
import secrets
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import PlainTextResponse, RedirectResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles
from starlette.templating import Jinja2Templates

from . import db
from .data import get_source
from .planner import HALF, build_plan, feasibility, fmt_pace, fmt_time

BASE = Path(__file__).parent
templates = Jinja2Templates(directory=str(BASE / "templates"))
templates.env.filters["hm"] = lambda m: f"{m // 60} h {m % 60:02d}"
templates.env.filters["de"] = lambda x, nd=1: f"{x:.{nd}f}".replace(".", ",")

JOURNAL_ITEMS = {"alkohol": "Alkohol gestern", "koffein": "Koffein nach 15 Uhr", "spaet_essen": "Spät gegessen"}


def parse_hms(text):
    parts = [int(p) for p in text.strip().split(":")]
    if len(parts) == 2:
        parts = [0] + parts
    if len(parts) != 3 or any(p < 0 for p in parts) or parts[1] > 59 or parts[2] > 59:
        raise ValueError
    return parts[0] * 3600 + parts[1] * 60 + parts[2]


def default_race(today):
    d = today + timedelta(weeks=18)
    return d + timedelta(days=(6 - d.weekday()) % 7)  # nächster Sonntag


class BasicAuth(BaseHTTPMiddleware):
    def __init__(self, app, password):
        super().__init__(app)
        self.password = password.encode()

    async def dispatch(self, request, call_next):
        if request.url.path == "/health":
            return await call_next(request)
        ok = False
        header = request.headers.get("authorization", "")
        if header.lower().startswith("basic "):
            try:
                _, _, given = base64.b64decode(header[6:]).decode().partition(":")
                ok = secrets.compare_digest(given.encode(), self.password)
            except Exception:
                ok = False
        if not ok:
            return PlainTextResponse("Anmeldung erforderlich", status_code=401,
                                     headers={"WWW-Authenticate": 'Basic realm="Fitness"'})
        return await call_next(request)


async def health(request):
    return PlainTextResponse("ok")


async def heute(request):
    src = get_source()
    day = date.today().isoformat()
    return templates.TemplateResponse(request, "heute.html", dict(
        active="heute", sample=src.is_sample, d=src.today(),
        journal=db.get_journal(day), items=JOURNAL_ITEMS, today=date.today()))


async def journal(request):
    origin = request.headers.get("origin")
    if origin and urlparse(origin).netloc != request.headers.get("host"):
        return PlainTextResponse("Verboten", status_code=403)
    form = parse_qs((await request.body()).decode("utf-8", "replace"))
    item = (form.get("item") or [""])[0]
    if item not in JOURNAL_ITEMS:
        return PlainTextResponse("Unbekannter Eintrag", status_code=400)
    day = date.today().isoformat()
    db.set_journal(day, item, not db.get_journal(day).get(item, False))
    return RedirectResponse("/", status_code=303)


async def aktivitaeten(request):
    src = get_source()
    return templates.TemplateResponse(request, "aktivitaeten.html", dict(
        active="aktivitaeten", sample=src.is_sample, acts=src.activities()))


async def plan(request):
    src = get_source()
    today = date.today()
    q = request.query_params
    error, p = None, None
    try:
        race = date.fromisoformat(q.get("datum", default_race(today).isoformat()))
    except ValueError:
        race, error = default_race(today), "Datum nicht lesbar. Nutze das Format JJJJ-MM-TT."
    try:
        goal_s = parse_hms(q.get("ziel", "2:00:00"))
        if not 4500 <= goal_s <= 12600:
            raise ValueError
    except ValueError:
        goal_s, error = 7200, error or "Zielzeit nicht lesbar oder unrealistisch. Beispiel: 2:00:00."
    if not error:
        weeks = (race - (today + timedelta(days=(7 - today.weekday()) % 7))).days // 7 + 1
        if race.weekday() != 6:
            error = "Der Plan geht von einem Sonntag als Renntag aus. Wähle einen Sonntag."
        elif not 8 <= weeks <= 30:
            error = "Der Plan braucht zwischen 8 und 30 Wochen bis zum Rennen."
    if not error:
        p = build_plan(src.athlete(), race, goal_s, today)
    pred, gap, verdict = feasibility(src.athlete(), goal_s)
    return templates.TemplateResponse(request, "plan.html", dict(
        active="plan", sample=src.is_sample, error=error, p=p, race=race, goal=fmt_time(goal_s),
        goal_pace=fmt_pace(goal_s / HALF), pred=fmt_time(pred), gap=round(gap * 100), verdict=verdict))


def create_app():
    password = os.environ.get("APP_PASSWORD", "")
    allow_open = os.environ.get("APP_ALLOW_OPEN") == "1"
    middleware = []
    if password:
        if len(password) < 8:
            raise RuntimeError("APP_PASSWORD muss mindestens 8 Zeichen haben.")
        middleware.append(Middleware(BasicAuth, password=password))
    elif not allow_open:
        raise RuntimeError("APP_PASSWORD ist nicht gesetzt. Für lokale Tests ohne Passwort: APP_ALLOW_OPEN=1.")
    routes = [
        Route("/health", health),
        Route("/", heute),
        Route("/journal", journal, methods=["POST"]),
        Route("/aktivitaeten", aktivitaeten),
        Route("/plan", plan),
        Mount("/static", StaticFiles(directory=str(BASE / "static")), name="static"),
    ]
    return Starlette(routes=routes, middleware=middleware)


app = create_app()
