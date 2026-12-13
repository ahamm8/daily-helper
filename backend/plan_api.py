from datetime import date

from fastapi import APIRouter, Depends, HTTPException

import clock
import events_db
import gsync
import planning
import tasks_db
from auth import require_api_key
from google_client import GoogleAuthExpired, GoogleError

router = APIRouter(prefix="/plan", dependencies=[Depends(require_api_key)])


def block_event(block) -> dict:
    suffix = f" ({block.part}/{block.parts})" if block.parts > 1 else ""
    return {
        "title": block.title + suffix,
        "date": block.start.date(),
        "all_day": False,
        "start_time": block.start.time(),
        "end_time": block.end.time(),
        "category": "task",
        "notes": "",
        "repeat": "none",
        "weekdays": [],
        "until": None,
        "task_id": block.task_id,
    }


@router.post("/lock")
def lock_plan(day: date):
    tasks_db.roll_missed_routines(clock.today())
    plan = planning.plan_for(day, clock.now())
    if plan is None or not plan.blocks:
        return {"locked": 0}
    fields = [block_event(b) for b in plan.blocks]
    cal = gsync.calendar()
    if cal is None:
        for f in fields:
            events_db.add_event(f)
        return {"locked": len(fields)}
    try:
        for f in fields:
            gsync.create_event(cal, f)
        gsync.refresh_after_write(cal)
    except GoogleAuthExpired:
        raise HTTPException(503, "Google access expired. Reconnect Google Calendar in Settings.")
    except GoogleError:
        raise HTTPException(502, "Google Calendar didn't accept the plan. Try again.")
    return {"locked": len(fields)}
