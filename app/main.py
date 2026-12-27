"""The server. It moves a run one step at a time, so the page can show each step as soon as it is ready."""
import json
import os
import time
import uuid
from contextvars import copy_context
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from langgraph.types import Command
from pydantic import BaseModel, Field

from app import ai
from app.crm import save_to_hubspot
from app.region import address_is_fine, country_is_fine
from app.store import Store
from app.team import KNOWN, build, names_in, new_run
from world.real import SearchError
from world.web import SHOPS

ROOT = Path(__file__).parent.parent
COOKIE, FOR_ONE, FOR_ALL = "footnote_visitor", 5, 25  # live runs in 24 hours
REAL_FOR_ONE, REAL_FOR_ALL = 2, 4  # runs on the real internet. The free search plan has 1,000 credits a month
ONE_STEP = 55  # seconds. After that the page offers "Try again", and nothing is lost


class NewRun(BaseModel):
    goal: str = Field(min_length=8, max_length=160)
    want: int = Field(3, ge=1, le=3)
    web: Literal["demo", "real"] = "demo"
    sells: str = Field("", max_length=120)


class Draft(BaseModel):
    subject: str = Field(max_length=150)
    body: str = Field(max_length=3000)


class Answer(BaseModel):
    shops: list[str] = Field(max_length=5)
    emails: dict[str, Draft] = {}


class Refused(Exception):
    def __init__(self, status: int, message: str, reason: str = ""):
        self.status, self.message, self.reason = status, message, reason


def create_app(database: str, has_ai: bool, check_address: bool = False, hubspot: str = "", fresh: bool = True, for_one: int | None = None, has_search: bool = False) -> FastAPI:
    app, store = FastAPI(title="Footnote", docs_url=None, redoc_url=None), Store(database)

    @app.exception_handler(Refused)
    def refused(_: Request, error: Refused):
        return JSONResponse({"message": error.message, "reason": error.reason}, error.status)

    def visitor(request: Request) -> str:
        return request.cookies.get(COOKIE, "")[:40]

    def may_ask(request: Request) -> bool:
        """The free plan of Gemini does not cover visitors from the EU, the UK and Switzerland."""
        address = request.client.host if request.client else ""
        return has_ai and (not check_address or (country_is_fine(request.headers["cloudfront-viewer-country"]) if "cloudfront-viewer-country" in request.headers else address_is_fine(address)))

    def mine(run: str, request: Request):
        row = store.run(run, visitor(request))
        if not row:
            raise Refused(404, "This run has ended. Please start a new one.", "gone")
        return row

    def look(team, config: dict, seen: int, row) -> dict:
        state = team.get_state(config)
        log = state.values.get("log", [])
        return {"id": row["id"], "goal": row["goal"], "want": row["want"], "web": row["web"] or "demo", "log": log[seen:], "steps": len(log), "waiting": state.next == ("you",), "done": bool(log) and not state.next}

    def move(row, seen: int, first=None) -> dict:
        """One step of the graph. If a second window asks at the same time, it only looks."""
        meter, config = ai.Meter(fresh=fresh, waits=(8, 15), until=time.time() + ONE_STEP), {"configurable": {"thread_id": row["id"]}, "run_name": "Footnote, live"}
        if not store.take(row["id"]):
            raise Refused(409, "This run is just working. One moment.", "busy")
        try:
            with store.checkpoints() as saver:
                team = build(saver)
                before = team.get_state(config)
                if first is None and before.next == ("you",):
                    return look(team, config, seen, row)  # it waits for a person
                if first is None and before.values and not before.next:
                    return look(team, config, seen, row)  # finished
                start = first if first is not None else (None if before.values else new_run(row["goal"], row["want"], row["web"] or "demo", row["sells"] or ""))

                def go():
                    ai.meter.set(meter)
                    team.invoke(start, config, interrupt_after="*")
                    state = team.get_state(config)
                    if state.next == ("you",) and not state.interrupts:
                        team.invoke(None, config)  # walk up to the point where it waits
                copy_context().run(go)
                return look(team, config, seen, row)
        except ai.UsedUp:
            raise Refused(503, "The free AI is used up for today. This run is saved, so you can go on tomorrow. The recorded run always works.", "limit") from None
        except ai.AiError as error:
            raise Refused(503, f"{error} Nothing is lost." if isinstance(error, SearchError) else "The free AI is busy right now. Nothing is lost, please try again in a minute.", str(error)) from None
        finally:
            store.give_back(row["id"], meter.requests)

    def real_left(who: str) -> int:
        """How many runs on the real internet this visitor can still start today."""
        if not has_search:
            return 0
        return max(0, min((for_one or REAL_FOR_ONE) - (store.count_today(who, "real") if who else 0), (for_one or REAL_FOR_ALL) - store.count_today(web="real")))

    @app.get("/api/start")
    def start(request: Request, response: Response) -> dict:
        who = visitor(request)
        if not who:
            response.set_cookie(COOKIE, uuid.uuid4().hex, max_age=30 * 86400, httponly=True, samesite="lax", secure=request.url.scheme == "https")
        left = max(0, min((for_one or FOR_ONE) - (store.count_today(who) if who else 0), FOR_ALL - store.count_today()))
        return {"live": may_ask(request), "left": left, "has_search": has_search, "real_left": min(left, real_left(who)), "goal": KNOWN["goal"], "sells": KNOWN["we_sell"], "today": KNOWN["today"],
                "shops": {address: {k: v for k, v in shop.items() if k != "broken"} for address, shop in SHOPS.items()}}

    @app.post("/api/runs")
    def begin(new: NewRun, request: Request) -> dict:
        who = visitor(request)
        if not who:
            raise Refused(400, "Please load the page again. Your browser must allow one cookie.")
        if not may_ask(request):
            raise Refused(403, "Live runs are not possible here. Please watch the recorded run.", "region")
        if store.count_today(who) >= (for_one or FOR_ONE) or store.count_today() >= FOR_ALL:
            raise Refused(429, "The live runs for today are used up. Please watch the recorded run, or come back tomorrow.", "limit")
        if new.web == "real" and not real_left(who):
            raise Refused(429, "The searches on the real internet are used up for today. The demo shops still work.", "limit")
        store.tidy_up()
        run = uuid.uuid4().hex
        store.add_run(run, who, " ".join(new.goal.split()), new.want, new.web, " ".join(new.sells.split()))
        return {"id": run}

    @app.get("/api/runs/{run}")
    def again(run: str, request: Request) -> dict:
        row = mine(run, request)
        with store.checkpoints() as saver:
            answer = look(build(saver), {"configurable": {"thread_id": run}}, 0, row)
        return answer | {"requests": row["requests"], "saved": store.saved_companies(run)}

    @app.post("/api/runs/{run}/next")
    def step(run: str, request: Request, seen: int = 0) -> dict:
        row = mine(run, request)
        answer = move(row, seen)
        return answer | {"requests": store.run(run, row["visitor"])["requests"]}

    @app.post("/api/runs/{run}/approve")
    def approve(run: str, answer: Answer, request: Request) -> dict:
        row = mine(run, request)
        with store.checkpoints() as saver:
            state = build(saver).get_state({"configurable": {"thread_id": run}})
        if state.next == ("you",):
            move(row, 0, Command(resume=answer.model_dump()))
            with store.checkpoints() as saver:
                state = build(saver).get_state({"configurable": {"thread_id": run}})
        elif "approved" not in state.values:
            raise Refused(409, "The team is not ready yet.", "early")
        trouble = ""
        for _ in range(100):  # one press at a time. The others wait for a moment
            if store.take(run):
                break
            time.sleep(0.25)
        else:
            raise Refused(409, "This run is just working. One moment.", "busy")
        try:
            # HubSpot's own search knows a new company only after some seconds. So our list says what is already there
            done = {company["shop"] for company in store.saved_companies(run)}
            for shop in state.values["approved"]:
                if shop in done:
                    continue
                email = state.values["emails"][shop]
                content = {"name": names_in(state.values)[shop], "subject": email["subject"], "body": email["body"], "facts": email["facts"]}
                if hubspot:
                    try:
                        save_to_hubspot(shop, content, hubspot)
                    except Exception as error:  # the company stays approved, and a new press tries again
                        trouble = f"HubSpot did not answer ({type(error).__name__}). Please press again."
                        continue
                store.save_company(run, shop, content)
        finally:
            store.give_back(run, 0)
        return {"saved": store.saved_companies(run), "where": "HubSpot" if hubspot else "the demo list", "trouble": trouble}

    @app.middleware("http")
    async def heads(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        elif request.url.path.startswith(("/img/", "/fonts/")):
            response.headers["Cache-Control"] = "public, max-age=604800"
        else:
            response.headers["Cache-Control"] = "no-cache"
        return response

    app.mount("/", StaticFiles(directory=ROOT / "web", html=True))
    return app


def from_settings() -> FastAPI:
    data = os.getenv("DATA_FOLDER", str(ROOT / "data"))
    return create_app(os.getenv("DATABASE_URL") or f"sqlite:///{data}/footnote.db", has_ai=bool(os.getenv("GEMINI_API_KEY")),
                      check_address=os.getenv("CHECK_ADDRESS") == "yes", hubspot=os.getenv("HUBSPOT_TOKEN", "").strip(), has_search=bool(os.getenv("TAVILY_API_KEY", "").strip()), fresh=os.getenv("SAVED_ANSWERS") != "yes",
                      for_one=None if os.getenv("CHECK_ADDRESS") == "yes" else FOR_ALL)  # alone on a laptop there is only the limit for all
