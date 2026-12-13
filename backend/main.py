from contextlib import asynccontextmanager
from datetime import date, timedelta

from fastapi import APIRouter, Depends, FastAPI, HTTPException

import clock
import db
import events_db
import google_api
import gsync
import plan_api
import photo_store
import photos_api
import planning
import settings_store
import tasks_db
from agenda import build_day, build_week
import events_api
import tasks_api
import weather
from auth import require_api_key
from formality import Level, get_today_formality
from picker import LAUNDRY_TYPES, rank_outfits
from brief import DETAIL_DAYS, build_brief, send_time
from schemas import BriefsOut, DayOut, WeekOut, ItemIn, ItemOut, OutfitResponse, SettingsIn, WeatherOut, WearRequest


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="Daily Helper", lifespan=lifespan)
api = APIRouter(dependencies=[Depends(require_api_key)])


@app.get("/")
def health_check():
    db.ping()
    return {"status": "ok"}


@api.get("/items", response_model=list[ItemOut])
def list_items():
    return photo_store.with_links(db.list_items())


@api.post("/items", response_model=ItemOut, status_code=201)
def add_item(item: ItemIn):
    return photo_store.with_link(db.add_item(item.model_dump()))


@api.put("/items/{item_id}", response_model=ItemOut)
def update_item(item_id: int, item: ItemIn):
    updated = db.update_item(item_id, item.model_dump())
    if updated is None:
        raise HTTPException(404, "Item not found")
    return photo_store.with_link(updated)


@api.delete("/items/{item_id}", status_code=204)
def delete_item(item_id: int):
    item = db.get_item(item_id)
    if item is None or not db.delete_item(item_id):
        raise HTTPException(404, "Item not found")
    photo_store.remove_quietly(item.photo_path)


def today_weather():
    try:
        return weather.get_today()
    except weather.WeatherUnavailable as e:
        raise HTTPException(502, f"Weather service unavailable ({e})")


@api.get("/weather", response_model=WeatherOut)
def get_weather():
    return today_weather()


@api.get("/outfit", response_model=OutfitResponse)
def get_outfit(formality: Level | None = None, rank: int = 0):
    gsync.sync_if_due()
    today = clock.today()
    level, reason = get_today_formality(formality, events_db.list_events(today, today))
    w = today_weather()
    items = db.list_items()
    result = rank_outfits(items, w, level, today)
    total = len(result.outfits)
    rank = rank % total if total else 0
    best = result.outfits[rank] if total else None
    picks = best.picks if best else []
    return {
        "weather": w,
        "formality": level,
        "formality_reason": reason,
        "rank": rank,
        "total": total,
        "score": best.score if best else None,
        "picks": [{"item": item, "reason": p.reason} for item, p in zip(photo_store.with_links([p.item for p in picks]), picks)],
        "notes": result.notes,
        "worn_today": photo_store.with_links([i for i in items if i.last_worn == today]),
    }


@api.post("/outfit/wear")
def wear_outfit(request: WearRequest):
    updated = db.mark_worn(request.item_ids, clock.today(), LAUNDRY_TYPES)
    return {"updated": updated}


@api.post("/laundry")
def laundry_done():
    return {"cleaned": db.do_laundry()}


@api.get("/settings", response_model=SettingsIn)
def get_settings():
    return settings_store.load_all()


@api.put("/settings", response_model=SettingsIn)
def put_settings(body: SettingsIn):
    return settings_store.save(body.model_dump())


@api.get("/brief", response_model=BriefsOut)
def get_briefs():
    gsync.sync_if_due()
    tasks_db.roll_missed_routines(clock.today())
    values = settings_store.load_all()
    today, now = clock.today(), clock.now()
    try:
        forecast = weather.get_forecast()
    except weather.WeatherUnavailable:
        forecast = {}
    days = [today + timedelta(days=i) for i in range(7)]
    events = events_db.list_events(days[0], days[-1])
    tasks = tasks_db.list_tasks()
    briefs = []
    for day in days:
        send_at = send_time(day, values["notify_mon_thu"], values["notify_fri_sun"])
        if send_at <= now:
            continue
        day_events = [e for e in events if e["date"] == day]
        detailed = (day - today).days <= DETAIL_DAYS
        briefs.append(build_brief(day, send_at, forecast.get(day), day_events, tasks, detailed))
    return {"enabled": values["notify_on"], "briefs": briefs}


@api.get("/day", response_model=DayOut)
def get_day(day: date | None = None, refresh: bool = False):
    gsync.sync_if_due(force=refresh)
    tasks_db.roll_missed_routines(clock.today())
    day = day or clock.today()
    now = clock.now()
    result = build_day(day, events_db.list_events(day, day), tasks_db.list_tasks(), now)
    result["plan"] = planning.plan_for(day, now)
    return result


@api.get("/week", response_model=WeekOut)
def get_week(start: date | None = None):
    gsync.sync_if_due()
    tasks_db.roll_missed_routines(clock.today())
    start = start or clock.today()
    monday = start - timedelta(days=start.weekday())
    events = events_db.list_events(monday, monday + timedelta(days=6))
    return build_week(monday, events, tasks_db.list_tasks(), settings_store.load(), clock.now())


app.include_router(api)
app.include_router(photos_api.router)
app.include_router(events_api.router)
app.include_router(tasks_api.router)
app.include_router(plan_api.router)
app.include_router(google_api.protected)
app.include_router(google_api.public)
