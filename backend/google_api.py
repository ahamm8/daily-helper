import os
import secrets
from datetime import timedelta
from html import escape

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse

import clock
import google_store
from auth import require_api_key
from google_client import GoogleError, consent_url, exchange_code

STATE_MINUTES = 10

protected = APIRouter(prefix="/google", dependencies=[Depends(require_api_key)])
public = APIRouter(prefix="/google")


def settings() -> dict:
    names = ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REDIRECT_URI")
    values = {name: os.environ.get(name) for name in names}
    if not all(values.values()):
        raise HTTPException(503, "Google Calendar isn't set up on the server yet")
    return values


def http_client() -> httpx.Client:
    return httpx.Client(timeout=20)


def page(title: str, message: str, status: int = 200) -> HTMLResponse:
    body = f"""<!DOCTYPE html><html><head><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title></head>
<body style="font-family:-apple-system,sans-serif;padding:40px 24px;text-align:center">
<h1 style="font-size:28px">{escape(title)}</h1><p style="font-size:18px;color:#555">{escape(message)}</p></body></html>"""
    return HTMLResponse(body, status_code=status)


@protected.post("/connect")
def start_connect():
    config = settings()
    state = secrets.token_urlsafe(32)
    google_store.save_state(state, clock.now() + timedelta(minutes=STATE_MINUTES))
    return {"url": consent_url(config["GOOGLE_CLIENT_ID"], config["GOOGLE_REDIRECT_URI"], state)}


@public.get("/callback", response_class=HTMLResponse)
def finish_connect(state: str = "", code: str = "", error: str = ""):
    if not google_store.consume_state(state, clock.now()):
        return page("Link expired", "Start again from Daily Helper: Settings → Connect Google Calendar.", 400)
    if error or not code:
        return page("Not connected", "Google access wasn't granted. You can try again from Settings.", 400)
    config = settings()
    try:
        with http_client() as http:
            token = exchange_code(http, config["GOOGLE_CLIENT_ID"], config["GOOGLE_CLIENT_SECRET"],
                                  config["GOOGLE_REDIRECT_URI"], code)
    except GoogleError:
        return page("Not connected", "Google rejected the sign-in. Try again from Settings.", 502)
    google_store.save_refresh_token(token)
    return page("Connected ✓", "Google Calendar is linked. Switch back to Expo Go.")


@protected.get("/status")
def status():
    row = google_store.get_row() or {}
    return {
        "configured": all(os.environ.get(n) for n in ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REDIRECT_URI")),
        "connected": bool(row.get("refresh_token")),
        "last_sync_at": row.get("last_sync_at"),
        "sync_error": row.get("sync_error"),
    }


@protected.post("/disconnect")
def disconnect():
    token = google_store.refresh_token()
    if token:
        try:
            with http_client() as http:
                http.post("https://oauth2.googleapis.com/revoke", data={"token": token})
        except httpx.HTTPError:
            pass
    google_store.clear()
    return {"connected": False}
