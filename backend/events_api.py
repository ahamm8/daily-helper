from datetime import date

from fastapi import APIRouter, Depends, HTTPException

import events_db
from auth import require_api_key
from schemas import EventIn, EventOut, Scope

router = APIRouter(prefix="/events", dependencies=[Depends(require_api_key)])


@router.get("", response_model=list[EventOut])
def list_events(start: date, end: date):
    return events_db.list_events(start, end)


@router.get("/{event_id}", response_model=EventOut)
def get_event(event_id: int):
    event = events_db.get_event(event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    return event


@router.post("", response_model=list[EventOut], status_code=201)
def add_event(event: EventIn):
    try:
        return events_db.add_event(event.model_dump())
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.put("/{event_id}", status_code=204)
def update_event(event_id: int, event: EventIn, scope: Scope = "this"):
    try:
        found = events_db.update_event(event_id, event.model_dump(), scope)
    except ValueError as e:
        raise HTTPException(422, str(e))
    if not found:
        raise HTTPException(404, "Event not found")


@router.delete("/{event_id}", status_code=204)
def delete_event(event_id: int, scope: Scope = "this"):
    if not events_db.delete_event(event_id, scope):
        raise HTTPException(404, "Event not found")
