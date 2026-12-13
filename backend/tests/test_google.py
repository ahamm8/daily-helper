from datetime import date, time
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from gcal_convert import from_google, to_google
from google_client import (
    EVENTS_URL, GoogleAuthExpired, GoogleCalendar, GoogleError, consent_url, exchange_code,
)

CLASS = {
    "title": "ECE 2020", "date": date(2027, 1, 12), "all_day": False,
    "start_time": time(9, 30), "end_time": time(10, 45), "category": "class", "notes": "Room 101",
    "repeat": "weekly", "weekdays": [1, 3], "until": date(2027, 5, 4),
}


class FakeGoogle:
    def __init__(self):
        self.requests = []
        self.token_responses = [httpx.Response(200, json={"access_token": "tok1", "expires_in": 3600})]
        self.api_responses = []

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.url.host == "oauth2.googleapis.com":
            return self.token_responses.pop(0)
        return self.api_responses.pop(0)

    def calendar(self):
        http = httpx.Client(transport=httpx.MockTransport(self.handle))
        return GoogleCalendar(http, "client-id", "secret", "refresh-123")


def test_consent_url_asks_for_offline_access():
    query = parse_qs(urlparse(consent_url("cid", "https://x/cb", "state-1")).query)
    assert query["access_type"] == ["offline"]
    assert query["prompt"] == ["consent"]
    assert query["scope"] == ["https://www.googleapis.com/auth/calendar.events"]
    assert query["state"] == ["state-1"]


def test_exchange_code_returns_refresh_token():
    def handle(request):
        assert b"grant_type=authorization_code" in request.content
        return httpx.Response(200, json={"access_token": "a", "refresh_token": "r-1"})
    http = httpx.Client(transport=httpx.MockTransport(handle))
    assert exchange_code(http, "cid", "secret", "https://x/cb", "code-1") == "r-1"


def test_request_refreshes_then_sends_bearer_token():
    google = FakeGoogle()
    google.api_responses = [httpx.Response(200, json={"items": [{"id": "e1"}]})]
    events = google.calendar().list_instances("2027-01-01T00:00:00Z", "2027-02-01T00:00:00Z")
    assert events == [{"id": "e1"}]
    api_call = google.requests[1]
    assert api_call.headers["Authorization"] == "Bearer tok1"
    assert api_call.url.params["singleEvents"] == "true"


def test_list_follows_pages():
    google = FakeGoogle()
    google.api_responses = [
        httpx.Response(200, json={"items": [{"id": "a"}], "nextPageToken": "p2"}),
        httpx.Response(200, json={"items": [{"id": "b"}]}),
    ]
    assert [e["id"] for e in google.calendar().list_instances("x", "y")] == ["a", "b"]
    assert google.requests[2].url.params["pageToken"] == "p2"


def test_401_refreshes_once_and_retries():
    google = FakeGoogle()
    google.token_responses.append(httpx.Response(200, json={"access_token": "tok2", "expires_in": 3600}))
    google.api_responses = [httpx.Response(401), httpx.Response(200, json={"id": "e1"})]
    assert google.calendar().get("e1") == {"id": "e1"}
    assert google.requests[-1].headers["Authorization"] == "Bearer tok2"


def test_revoked_refresh_token_raises_auth_expired():
    google = FakeGoogle()
    google.token_responses = [httpx.Response(400, json={"error": "invalid_grant"})]
    with pytest.raises(GoogleAuthExpired):
        google.calendar().get("e1")


def test_api_error_raises():
    google = FakeGoogle()
    google.api_responses = [httpx.Response(404, text="Not Found")]
    with pytest.raises(GoogleError) as error:
        google.calendar().get("missing")
    assert error.value.status == 404


def test_cancel_instance_patches_status():
    google = FakeGoogle()
    google.api_responses = [httpx.Response(200, json={"id": "e1_20270112", "status": "cancelled"})]
    google.calendar().cancel_instance("e1_20270112")
    request = google.requests[1]
    assert request.method == "PATCH"
    assert str(request.url) == f"{EVENTS_URL}/e1_20270112"
    assert request.content == b'{"status":"cancelled"}'


def test_to_google_timed_series():
    body = to_google(CLASS)
    assert body["start"] == {"dateTime": "2027-01-12T09:30:00", "timeZone": "America/New_York"}
    assert body["end"]["dateTime"] == "2027-01-12T10:45:00"
    assert body["recurrence"] == ["RRULE:FREQ=WEEKLY;BYDAY=TU,TH;UNTIL=20270505T035959Z"]
    assert body["extendedProperties"]["private"]["category"] == "class"
    assert body["description"] == "Room 101"


def test_to_google_all_day_end_is_exclusive_and_instance_has_no_recurrence():
    body = to_google({**CLASS, "all_day": True, "start_time": None, "end_time": None}, include_recurrence=False)
    assert body["start"] == {"date": "2027-01-12"} and body["end"] == {"date": "2027-01-13"}
    assert "recurrence" not in body


def test_from_google_timed_instance_converts_to_local_time():
    rows = from_google({
        "id": "abc_20270112T143000Z", "recurringEventId": "abc", "summary": "ECE 2020",
        "start": {"dateTime": "2027-01-12T14:30:00Z"}, "end": {"dateTime": "2027-01-12T15:45:00Z"},
        "extendedProperties": {"private": {"category": "class"}},
    })
    assert rows == [{
        "title": "ECE 2020", "notes": "", "category": "class", "task_id": None, "google_id": "abc_20270112T143000Z",
        "google_series_id": "abc", "date": date(2027, 1, 12), "all_day": False,
        "start_time": time(9, 30), "end_time": time(10, 45),
    }]


def test_from_google_overnight_event_ends_at_midnight():
    rows = from_google({"id": "n", "start": {"dateTime": "2027-01-12T22:00:00-05:00"},
                        "end": {"dateTime": "2027-01-13T02:00:00-05:00"}})
    assert (rows[0]["date"], rows[0]["end_time"]) == (date(2027, 1, 12), time(23, 59))


def test_from_google_multi_day_all_day_makes_one_row_per_day():
    rows = from_google({"id": "trip", "summary": "Trip", "start": {"date": "2027-03-13"}, "end": {"date": "2027-03-16"}})
    assert [r["date"].day for r in rows] == [13, 14, 15]
    assert rows[0]["title"] == "Trip" and rows[0]["all_day"] is True


def test_from_google_cancelled_and_untitled():
    assert from_google({"id": "x", "status": "cancelled"}) == []
    rows = from_google({"id": "y", "start": {"date": "2027-03-13"}, "end": {"date": "2027-03-14"}})
    assert rows[0]["title"] == "(No title)"


def test_to_google_moves_series_start_to_first_matching_day():
    body = to_google({**CLASS, "weekdays": [0, 2]})
    assert body["start"]["dateTime"] == "2027-01-13T09:30:00"
    assert body["end"]["dateTime"] == "2027-01-13T10:45:00"


def test_to_google_keeps_date_for_single_instance_edit():
    body = to_google({**CLASS, "weekdays": [0, 2]}, include_recurrence=False)
    assert body["start"]["dateTime"] == "2027-01-12T09:30:00"
