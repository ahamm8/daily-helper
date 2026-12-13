from datetime import date

from fastapi import APIRouter, Depends, HTTPException

import events_db
import gsync
from auth import require_api_key
from google_client import GoogleAuthExpired, GoogleError
from schemas import EventIn, EventOut, Scope

router = APIRouter(prefix="/events", dependencies=[Depends(require_api_key)])


def google_failure(error: Exception) -> HTTPException:
    if isinstance(error, GoogleAuthExpired):
        return HTTPException(503, "Google access expired. Reconnect Google Calendar in Settings.")
    if isinstance(error, ValueError):
        return HTTPException(422, str(error))
    return HTTPException(502, "Google Calendar didn't accept the change. Try again.")


def current_or_404(event_id: int) -> dict:
    event = events_db.get_event(event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    return event


@router.get("", response_model=list[EventOut])
def list_events(start: date, end: date):
    return events_db.list_events(start, end)


@router.get("/{event_id}", response_model=EventOut)
def get_event(event_id: int):
    return current_or_404(event_id)


@router.post("", response_model=list[EventOut], status_code=201)
def add_event(event: EventIn):
    try:
        event.check_new_series()
    except ValueError as e:
        raise HTTPException(422, str(e))
    fields = event.model_dump()
    cal = gsync.calendar()
    if cal is None:
        return events_db.add_event(fields)
    try:
        google_id = gsync.create_event(cal, fields)
        gsync.refresh_after_write(cal)
    except (GoogleError, GoogleAuthExpired) as e:
        raise google_failure(e)
    return events_db.events_for_google_id(google_id)


@router.put("/{event_id}", status_code=204)
def update_event(event_id: int, event: EventIn, scope: Scope = "this"):
    current = current_or_404(event_id)
    fields = event.model_dump()
    cal = gsync.calendar()
    if cal is None or current["google_id"] is None:
        try:
            events_db.update_event(event_id, fields, scope)
        except ValueError as e:
            raise HTTPException(422, str(e))
        return
    try:
        gsync.update_event(cal, current, fields, scope)
        gsync.refresh_after_write(cal)
    except (GoogleError, GoogleAuthExpired, ValueError) as e:
        raise google_failure(e)


@router.delete("/{event_id}", status_code=204)
def delete_event(event_id: int, scope: Scope = "this"):
    current = current_or_404(event_id)
    cal = gsync.calendar()
    if cal is None or current["google_id"] is None:
        events_db.delete_event(event_id, scope)
        return
    try:
        gsync.delete_event(cal, current, scope)
        gsync.refresh_after_write(cal)
    except (GoogleError, GoogleAuthExpired) as e:
        raise google_failure(e)
