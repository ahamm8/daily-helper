from datetime import date, datetime, time

import clock
from agenda import build_day

TODAY = date(2027, 1, 12)
NOW = datetime(2027, 1, 12, 14, 0)


def event(id, day=TODAY, start=None, all_day=False):
    return {"id": id, "date": day, "all_day": all_day, "start_time": start}


def task(id, due=None, at=time(23, 59), priority=2, done=False):
    return {"id": id, "due_date": due, "due_time": at if due else None, "priority": priority, "done": done}


def ids(items):
    return [i["id"] for i in items]


def test_events_split_and_sorted():
    events = [event(1, start=time(13)), event(2, start=time(9)), event(3, all_day=True), event(4, day=date(2027, 1, 13), start=time(8))]
    day = build_day(TODAY, events, [], NOW)
    assert ids(day["all_day"]) == [3]
    assert ids(day["timed"]) == [2, 1]


def test_today_shows_overdue_due_today_and_undated():
    tasks = [
        task(1, due=date(2027, 1, 10)),
        task(2, due=TODAY),
        task(3),
        task(4, due=date(2027, 1, 13)),
        task(5, due=TODAY, done=True),
    ]
    assert sorted(ids(build_day(TODAY, [], tasks, NOW)["tasks"])) == [1, 2, 3]


def test_other_day_shows_only_tasks_due_that_day():
    tasks = [task(1, due=date(2027, 1, 10)), task(2), task(3, due=date(2027, 1, 13))]
    assert ids(build_day(date(2027, 1, 13), [], tasks, NOW)["tasks"]) == [3]


def test_overdue_uses_due_time():
    tasks = [task(1, due=TODAY, at=time(12)), task(2, due=TODAY, at=time(16)), task(3, due=TODAY)]
    flags = {t["id"]: t["overdue"] for t in build_day(TODAY, [], tasks, NOW)["tasks"]}
    assert flags == {1: True, 2: False, 3: False}


def test_task_order_overdue_then_priority_then_due():
    tasks = [
        task(1),
        task(2, due=TODAY, at=time(18), priority=2),
        task(3, due=TODAY, at=time(16), priority=2),
        task(4, due=TODAY, priority=3),
        task(5, due=date(2027, 1, 11), priority=1),
    ]
    assert ids(build_day(TODAY, [], tasks, NOW)["tasks"]) == [5, 4, 3, 2, 1]


def test_day_endpoint(client, monkeypatch):
    monkeypatch.setattr(clock, "now", lambda: NOW)
    monkeypatch.setattr(clock, "today", lambda: TODAY)
    client.post("/events", json={"title": "Class", "date": "2027-01-12", "start_time": "09:30", "end_time": "10:45"})
    client.post("/events", json={"title": "MLK Day prep", "date": "2027-01-12", "all_day": True})
    client.post("/tasks", json={"title": "Late HW", "due_date": "2027-01-11"})
    client.post("/tasks", json={"title": "Tomorrow", "due_date": "2027-01-13"})

    today = client.get("/day").json()
    assert today["date"] == "2027-01-12"
    assert [e["title"] for e in today["timed"]] == ["Class"]
    assert [e["title"] for e in today["all_day"]] == ["MLK Day prep"]
    assert [(t["title"], t["overdue"]) for t in today["tasks"]] == [("Late HW", True)]

    tomorrow = client.get("/day", params={"day": "2027-01-13"}).json()
    assert [t["title"] for t in tomorrow["tasks"]] == ["Tomorrow"]
