from datetime import date, timedelta

from fastapi import APIRouter, Depends

import clock
import events_db
import gsync
import planning
import settings_store
import tasks_db
import weather
from agenda import build_day, build_week
from auth import require_api_key
from brief import build_briefs
from schemas import BriefsOut, DayOut, WeekOut

router = APIRouter(dependencies=[Depends(require_api_key)])


def bring_up_to_date(force_sync: bool = False) -> None:
    gsync.sync_if_due(force=force_sync)
    tasks_db.roll_missed_routines(clock.today())


@router.get("/day", response_model=DayOut)
def get_day(day: date | None = None, refresh: bool = False):
    bring_up_to_date(force_sync=refresh)
    day = day or clock.today()
    now = clock.now()
    result = build_day(day, events_db.list_events(day, day), tasks_db.list_tasks(), now)
    result["plan"] = planning.plan_for(day, now)
    return result


@router.get("/week", response_model=WeekOut)
def get_week(start: date | None = None):
    bring_up_to_date()
    start = start or clock.today()
    monday = start - timedelta(days=start.weekday())
    events = events_db.list_events(monday, monday + timedelta(days=6))
    return build_week(monday, events, tasks_db.list_tasks(), settings_store.load(), clock.now())


@router.get("/brief", response_model=BriefsOut)
def get_briefs():
    bring_up_to_date()
    values = settings_store.load_all()
    today = clock.today()
    try:
        forecast = weather.get_forecast()
    except weather.WeatherUnavailable:
        forecast = {}
    events = events_db.list_events(today, today + timedelta(days=6))
    briefs = build_briefs(today, clock.now(), forecast, events, tasks_db.list_tasks(),
                          values["notify_mon_thu"], values["notify_fri_sun"])
    return {"enabled": values["notify_on"], "briefs": briefs}
