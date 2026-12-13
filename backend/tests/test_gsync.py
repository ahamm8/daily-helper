from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import select

import clock
import db
import google_store
import gsync
from fake_google import FakeCalendar

TODAY = date(2027, 1, 11)
NOW = datetime(2027, 1, 11, 9, 0)
TUE, THU = 1, 3
JAN = {"start": "2027-01-01", "end": "2027-01-31"}

CLASS = {
    "title": "ECE 2020", "date": "2027-01-12", "start_time": "09:30", "end_time": "10:45",
    "category": "class", "repeat": "weekly", "weekdays": [TUE, THU], "until": "2027-01-28",
}


@pytest.fixture
def google(client, monkeypatch):
    fake = FakeCalendar()
    connected = {"on": True}
    monkeypatch.setattr(gsync, "calendar", lambda: fake if connected["on"] else None)
    monkeypatch.setattr(clock, "now", lambda: NOW)
    monkeypatch.setattr(clock, "today", lambda: TODAY)
    fake.connected = connected
    return fake


def local(client):
    return client.get("/events", params=JAN).json()


def dates_and_titles(client):
    return [(e["date"][-2:], e["title"]) for e in local(client)]


def google_body(title, day, start="10:00", end="11:00", recurrence=None):
    body = {
        "summary": title,
        "start": {"dateTime": f"{day}T{start}:00", "timeZone": "America/New_York"},
        "end": {"dateTime": f"{day}T{end}:00", "timeZone": "America/New_York"},
    }
    if recurrence:
        body["recurrence"] = recurrence
    return body


def test_pull_imports_single_and_recurring(client, google):
    google.insert(google_body("Dentist", "2027-01-14", "14:00", "15:00"))
    google.insert(google_body("Gym", "2027-01-11", "07:00", "08:00", ["RRULE:FREQ=WEEKLY;BYDAY=MO;UNTIL=20270125"]))
    google.insert(google_body("Club", "2027-01-13", recurrence=["RRULE:FREQ=WEEKLY;INTERVAL=2;BYDAY=WE"]))
    client.get("/day", params={"refresh": True})
    events = local(client)
    assert [(e["date"][-2:], e["title"]) for e in events if e["title"] != "Club"] == [
        ("11", "Gym"), ("14", "Dentist"), ("18", "Gym"), ("25", "Gym")
    ]
    gym = next(e for e in events if e["title"] == "Gym")
    assert (gym["repeat"], gym["weekdays"], gym["until"]) == ("weekly", [0], "2027-01-25")
    assert gym["start_time"] == "07:00:00"
    club = next(e for e in events if e["title"] == "Club")
    assert club["repeat"] == "custom" and club["until"] is None


def test_pull_updates_and_deletes(client, google):
    dentist = google.insert(google_body("Dentist", "2027-01-14"))
    lunch = google.insert(google_body("Lunch", "2027-01-15"))
    client.get("/day", params={"refresh": True})
    google.patch(dentist["id"], {"summary": "Dentist (moved)"})
    google.delete(lunch["id"])
    client.get("/day", params={"refresh": True})
    assert dates_and_titles(client) == [("14", "Dentist (moved)")]


def test_sync_runs_at_most_every_five_minutes(client, google, monkeypatch):
    client.get("/day")
    google.insert(google_body("New", "2027-01-14"))
    client.get("/day")
    assert local(client) == []
    monkeypatch.setattr(clock, "now", lambda: NOW + timedelta(minutes=6))
    client.get("/day")
    assert dates_and_titles(client) == [("14", "New")]


def test_existing_local_events_upload_on_first_sync(client, google):
    google.connected["on"] = False
    client.post("/events", json=CLASS)
    client.post("/events", json={"title": "Dentist", "date": "2027-01-14", "start_time": "14:00", "end_time": "15:00"})
    google.connected["on"] = True
    client.get("/day")
    assert len(google.events) == 2
    events = local(client)
    assert len(events) == 7
    with db.engine.connect() as conn:
        assert conn.execute(select(db.events.c.id).where(db.events.c.google_id.is_(None))).first() is None
    client.get("/day", params={"refresh": True})
    assert len(google.events) == 2 and len(local(client)) == 7


def test_create_series_goes_to_google_first(client, google):
    created = client.post("/events", json=CLASS).json()
    assert len(created) == 6
    parent = next(iter(google.events.values()))
    assert parent["recurrence"] == ["RRULE:FREQ=WEEKLY;BYDAY=TU,TH;UNTIL=20270129T045959Z"]
    assert parent["extendedProperties"]["private"]["category"] == "class"
    assert {e["series_id"] for e in created} == {created[0]["series_id"]}


def test_edit_this_occurrence(client, google):
    created = client.post("/events", json=CLASS).json()
    second = created[1]
    r = client.put(f"/events/{second['id']}", params={"scope": "this"},
                   json={**CLASS, "date": second["date"], "start_time": "13:00", "end_time": "14:00"})
    assert r.status_code == 204
    times = [e["start_time"] for e in local(client)]
    assert times.count("13:00:00") == 1 and times.count("09:30:00") == 5


def test_edit_following_splits_in_google(client, google):
    created = client.post("/events", json=CLASS).json()
    fourth = created[3]
    r = client.put(f"/events/{fourth['id']}", params={"scope": "following"},
                   json={**CLASS, "date": fourth["date"], "title": "ECE 2020 (new room)"})
    assert r.status_code == 204
    assert len(google.events) == 2
    assert [t for _, t in dates_and_titles(client)] == ["ECE 2020"] * 3 + ["ECE 2020 (new room)"] * 3


def test_edit_all_patches_parent(client, google):
    created = client.post("/events", json=CLASS).json()
    r = client.put(f"/events/{created[2]['id']}", params={"scope": "all"},
                   json={**CLASS, "date": created[2]["date"], "weekdays": [0, 2]})
    assert r.status_code == 204
    assert len(google.events) == 1
    assert [d for d, _ in dates_and_titles(client)] == ["13", "18", "20", "25", "27"]


def test_delete_scopes(client, google):
    created = client.post("/events", json=CLASS).json()
    assert client.delete(f"/events/{created[0]['id']}", params={"scope": "this"}).status_code == 204
    assert len(local(client)) == 5
    after = local(client)
    assert client.delete(f"/events/{after[2]['id']}", params={"scope": "following"}).status_code == 204
    assert [d for d, _ in dates_and_titles(client)] == ["14", "19"]
    assert client.delete(f"/events/{local(client)[0]['id']}", params={"scope": "all"}).status_code == 204
    assert local(client) == [] and google.events == {}


def test_following_on_custom_series_is_rejected(client, google):
    google.insert(google_body("Club", "2027-01-13", recurrence=["RRULE:FREQ=WEEKLY;INTERVAL=2;BYDAY=WE"]))
    client.get("/day", params={"refresh": True})
    second = local(client)[1]
    r = client.put(f"/events/{second['id']}", params={"scope": "following"},
                   json={"title": "Club", "date": second["date"], "start_time": "10:00", "end_time": "11:00",
                         "repeat": "custom"})
    assert r.status_code == 422 and "Google Calendar" in r.json()["detail"]


def test_edit_all_on_custom_keeps_googles_rule(client, google):
    parent = google.insert(google_body("Club", "2027-01-13", recurrence=["RRULE:FREQ=WEEKLY;INTERVAL=2;BYDAY=WE"]))
    client.get("/day", params={"refresh": True})
    first = local(client)[0]
    client.put(f"/events/{first['id']}", params={"scope": "all"},
               json={"title": "Chess club", "date": first["date"], "start_time": "18:00", "end_time": "19:00",
                     "repeat": "custom"})
    assert google.events[parent["id"]]["recurrence"] == ["RRULE:FREQ=WEEKLY;INTERVAL=2;BYDAY=WE"]
    assert {e["title"] for e in local(client)} == {"Chess club"}


def test_google_outage_keeps_local_data_and_records_error(client, google):
    google.insert(google_body("Dentist", "2027-01-14"))
    client.get("/day", params={"refresh": True})
    google.fail = True
    assert client.get("/day", params={"refresh": True}).status_code == 200
    assert dates_and_titles(client) == [("14", "Dentist")]
    assert google_store.get_row()["sync_error"] == gsync.UNREACHABLE
    r = client.post("/events", json={"title": "x", "date": "2027-01-15", "start_time": "09:00", "end_time": "10:00"})
    assert r.status_code == 502


def test_new_series_still_needs_end_date_when_connected(client, google):
    assert client.post("/events", json={**CLASS, "until": None}).status_code == 422
