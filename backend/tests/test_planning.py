from datetime import date, datetime

import pytest

import clock

NOW = datetime(2027, 1, 12, 7, 0)


@pytest.fixture
def frozen(monkeypatch):
    monkeypatch.setattr(clock, "now", lambda: NOW)
    monkeypatch.setattr(clock, "today", lambda: NOW.date())


def plan(client, day="2027-01-12"):
    return client.get("/day", params={"day": day}).json()["plan"]


def test_plan_fits_task_around_events(client, frozen):
    client.post("/events", json={"title": "Class", "date": "2027-01-12", "start_time": "08:00", "end_time": "21:00"})
    client.post("/tasks", json={"title": "Lab report", "due_date": "2027-01-12", "duration_min": 45})
    blocks = plan(client)["blocks"]
    assert [(b["title"], b["start"], b["end"]) for b in blocks] == [
        ("Lab report", "2027-01-12T21:10:00", "2027-01-12T21:55:00")
    ]


def test_unplanned_reason_when_no_room(client, frozen):
    client.put("/settings", json={"work_start": "08:00", "work_end": "09:00", "buffer_min": 10})
    client.post("/tasks", json={"title": "Essay", "due_date": "2027-01-12", "due_time": "08:30", "duration_min": 60})
    result = plan(client)
    assert [(b["start"][-8:], b["end"][-8:]) for b in result["blocks"]] == [("08:00:00", "08:30:00")]
    assert [(u["minutes"], u["reason"]) for u in result["unplanned"]] == [(30, "not enough free time before 8:30 AM")]


def test_future_day_accounts_for_today(client, frozen):
    client.post("/tasks", json={"title": "Read", "duration_min": 60})
    assert len(plan(client)["blocks"]) == 1
    assert plan(client, "2027-01-13")["blocks"] == []


def test_all_day_events_do_not_block(client, frozen):
    client.post("/events", json={"title": "Holiday", "date": "2027-01-12", "all_day": True})
    client.post("/tasks", json={"title": "Read", "duration_min": 60})
    assert plan(client)["blocks"][0]["start"] == "2027-01-12T08:00:00"


def test_no_plan_for_past_or_far_future(client, frozen):
    assert plan(client, "2027-01-11") is None
    assert plan(client, "2027-02-12") is None
