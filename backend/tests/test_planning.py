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


def test_lock_in_creates_linked_events_and_stops_suggesting(client, frozen):
    client.post("/events", json={"title": "Class", "date": "2027-01-12", "start_time": "09:10", "end_time": "21:00"})
    task_id = client.post("/tasks", json={"title": "Lab report", "duration_min": 90}).json()["id"]
    assert client.post("/plan/lock", params={"day": "2027-01-12"}).json() == {"locked": 2}
    events = client.get("/events", params={"start": "2027-01-12", "end": "2027-01-12"}).json()
    locked = [e for e in events if e["task_id"] == task_id]
    assert [(e["title"], e["start_time"], e["category"]) for e in locked] == [
        ("Lab report (1/2)", "08:00:00", "task"), ("Lab report (2/2)", "21:10:00", "task"),
    ]
    assert plan(client)["blocks"] == [] and plan(client)["unplanned"] == []
    assert plan(client, "2027-01-13")["blocks"] == []


def test_lock_with_nothing_to_lock(client, frozen):
    assert client.post("/plan/lock", params={"day": "2027-01-12"}).json() == {"locked": 0}


def test_lock_through_google_keeps_task_link(client, frozen, monkeypatch):
    import gsync
    from fake_google import FakeCalendar
    fake = FakeCalendar()
    monkeypatch.setattr(gsync, "calendar", lambda: fake)
    task_id = client.post("/tasks", json={"title": "Read", "duration_min": 60}).json()["id"]
    assert client.post("/plan/lock", params={"day": "2027-01-12"}).json() == {"locked": 1}
    stored = next(iter(fake.events.values()))
    assert stored["extendedProperties"]["private"]["task_id"] == str(task_id)
    client.get("/day", params={"refresh": True})
    events = client.get("/events", params={"start": "2027-01-12", "end": "2027-01-12"}).json()
    assert [(e["title"], e["task_id"]) for e in events] == [("Read", task_id)]
    assert plan(client)["blocks"] == []


def test_finishing_task_clears_only_upcoming_blocks(client, monkeypatch):
    now = datetime(2027, 1, 12, 9, 30)
    monkeypatch.setattr(clock, "now", lambda: now)
    monkeypatch.setattr(clock, "today", lambda: now.date())
    task_id = client.post("/tasks", json={"title": "Report", "duration_min": 60}).json()["id"]
    block = {"date": "2027-01-12", "category": "task", "task_id": task_id}
    client.post("/events", json={**block, "title": "Report (1/3)", "start_time": "09:00", "end_time": "10:00"})
    client.post("/events", json={**block, "title": "Report (2/3)", "start_time": "13:00", "end_time": "14:00"})
    client.post("/events", json={**block, "title": "Report (3/3)", "date": "2027-01-13", "start_time": "08:00", "end_time": "09:00"})
    client.post("/events", json={"title": "Class", "date": "2027-01-12", "start_time": "15:00", "end_time": "16:00"})
    assert client.post(f"/tasks/{task_id}/complete").json()["done"] is True
    events = client.get("/events", params={"start": "2027-01-12", "end": "2027-01-13"}).json()
    assert [e["title"] for e in events] == ["Report (1/3)", "Class"]


def test_finishing_task_clears_blocks_in_google(client, frozen, monkeypatch):
    import gsync
    from fake_google import FakeCalendar
    fake = FakeCalendar()
    monkeypatch.setattr(gsync, "calendar", lambda: fake)
    task_id = client.post("/tasks", json={"title": "Read", "duration_min": 60}).json()["id"]
    client.post("/plan/lock", params={"day": "2027-01-12"})
    assert len(fake.events) == 1
    client.post(f"/tasks/{task_id}/complete")
    assert fake.events == {}
    assert client.get("/events", params={"start": "2027-01-12", "end": "2027-01-12"}).json() == []


def test_complete_missing_task_is_404(client):
    assert client.post("/tasks/999/complete").status_code == 404


def test_missed_routine_drops_but_assignment_stays(client, monkeypatch):
    now = datetime(2027, 1, 12, 7, 0)
    monkeypatch.setattr(clock, "now", lambda: now)
    monkeypatch.setattr(clock, "today", lambda: now.date())
    client.post("/tasks", json={"title": "Gym", "due_date": "2027-01-11", "repeat": "weekly", "weekdays": [0, 2]})
    client.post("/tasks", json={"title": "Stretch", "due_date": "2027-01-11", "repeat": "daily"})
    client.post("/tasks", json={"title": "HW 3", "due_date": "2027-01-11"})
    today = client.get("/day").json()["tasks"]
    assert [(t["title"], t["overdue"]) for t in today] == [("HW 3", True), ("Stretch", False)]
    wednesday = client.get("/day", params={"day": "2027-01-13"}).json()["tasks"]
    assert [t["title"] for t in wednesday] == ["Gym"]
