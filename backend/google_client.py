import time
from urllib.parse import urlencode

import httpx

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
EVENTS_URL = "https://www.googleapis.com/calendar/v3/calendars/primary/events"
SCOPE = "https://www.googleapis.com/auth/calendar.events"


class GoogleError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(f"Google Calendar error {status}: {message}")
        self.status = status


class GoogleAuthExpired(Exception):
    pass


def consent_url(client_id: str, redirect_uri: str, state: str) -> str:
    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": SCOPE,
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
    }
    return f"{AUTH_URL}?{urlencode(params)}"


def exchange_code(http: httpx.Client, client_id: str, client_secret: str, redirect_uri: str, code: str) -> str:
    response = http.post(TOKEN_URL, data={
        "grant_type": "authorization_code",
        "code": code,
        "client_id": client_id,
        "client_secret": client_secret,
        "redirect_uri": redirect_uri,
    })
    if response.status_code != 200:
        raise GoogleError(response.status_code, response.text)
    refresh_token = response.json().get("refresh_token")
    if not refresh_token:
        raise GoogleError(400, "Google did not return a refresh token")
    return refresh_token


class GoogleCalendar:
    def __init__(self, http: httpx.Client, client_id: str, client_secret: str, refresh_token: str):
        self.http = http
        self.client_id = client_id
        self.client_secret = client_secret
        self.refresh_token = refresh_token
        self.access_token = None
        self.expires_at = 0.0

    def refresh(self):
        response = self.http.post(TOKEN_URL, data={
            "grant_type": "refresh_token",
            "refresh_token": self.refresh_token,
            "client_id": self.client_id,
            "client_secret": self.client_secret,
        })
        if response.status_code in (400, 401):
            raise GoogleAuthExpired("Google access was revoked or expired. Reconnect Google Calendar.")
        if response.status_code != 200:
            raise GoogleError(response.status_code, response.text)
        body = response.json()
        self.access_token = body["access_token"]
        self.expires_at = time.time() + body.get("expires_in", 3600) - 60

    def request(self, method: str, url: str, **kwargs) -> dict | None:
        if self.access_token is None or time.time() >= self.expires_at:
            self.refresh()
        for attempt in range(2):
            headers = {"Authorization": f"Bearer {self.access_token}"}
            response = self.http.request(method, url, headers=headers, **kwargs)
            if response.status_code == 401 and attempt == 0:
                self.refresh()
                continue
            break
        if response.status_code >= 400:
            raise GoogleError(response.status_code, response.text)
        return response.json() if response.content else None

    def list_instances(self, time_min: str, time_max: str) -> list[dict]:
        events, page_token = [], None
        while True:
            params = {
                "timeMin": time_min,
                "timeMax": time_max,
                "singleEvents": "true",
                "maxResults": 2500,
            }
            if page_token:
                params["pageToken"] = page_token
            body = self.request("GET", EVENTS_URL, params=params)
            events.extend(body.get("items", []))
            page_token = body.get("nextPageToken")
            if not page_token:
                return events

    def series_instances(self, event_id: str, time_min: str, time_max: str) -> list[dict]:
        params = {"timeMin": time_min, "timeMax": time_max, "maxResults": 2500}
        return self.request("GET", f"{EVENTS_URL}/{event_id}/instances", params=params).get("items", [])

    def get(self, event_id: str) -> dict:
        return self.request("GET", f"{EVENTS_URL}/{event_id}")

    def insert(self, body: dict) -> dict:
        return self.request("POST", EVENTS_URL, json=body)

    def patch(self, event_id: str, body: dict) -> dict:
        return self.request("PATCH", f"{EVENTS_URL}/{event_id}", json=body)

    def delete(self, event_id: str) -> None:
        self.request("DELETE", f"{EVENTS_URL}/{event_id}")

    def cancel_instance(self, instance_id: str) -> dict:
        return self.patch(instance_id, {"status": "cancelled"})
