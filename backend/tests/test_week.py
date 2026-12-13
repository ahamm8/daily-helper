from datetime import date, datetime, time, timedelta

import clock
from agenda import build_week
from scheduler import Settings

MON = date(2027, 1, 11)
TUE = date(2027, 1, 12)
NOW = datetime(2027, 1, 12, 14, 0)
S = Settings()


def day_of(n):
    return MON + timedelta(days=n)


def event(id, day, start=None, end=None, all_day=False):
    return {"id": id, "date": day, "all_day": all_day, "start_time": start, "end_time": end}


def task(id, due=None, mins=30, repeat="none", weekdays=(), done=False):
    return {"id": id, "due_date": due, "due_time": time(23, 59) if due else None, "priority": 2, "done": done,
            "duration_min": mins, "repeat": repeat, "weekdays": list(weekdays)}


def week(events=(), tasks=()):
    return build_week(MON, list(events), list(tasks), S, NOW)["days"]


def task_ids(day):
    return [(t["id"], t["preview"]) for t in day["tasks"]]


def test_seven_days_from_monday():
    days = week()
    assert [d["date"] for d in days] == [day_of(i) for i in range(7)]
    assert [d["past"] for d in days] == [True] + [False] * 6


def test_past_day_shows_events_only():
    days = week([event(1, MON, time(9), time(10))], [task(1, due=MON)])
    assert [e["id"] for e in days[0]["timed"]] == [1]
    assert days[0]["tasks"] == [] and days[0]["free_min"] is None and days[0]["task_min"] == 0


def test_overdue_and_undated_go_under_today():
    days = week(tasks=[task(1, due=MON), task(2), task(3, due=day_of(3))])
    assert sorted(task_ids(days[1])) == [(1, False), (2, False)]
    assert task_ids(days[3]) == [(3, False)]


def test_repeating_task_previews_on_later_matching_days():
    gym = task(1, due=TUE, mins=60, repeat="weekly", weekdays=[1, 3, 5])
    days = week(tasks=[gym])
    assert task_ids(days[1]) == [(1, False)]
    assert task_ids(days[3]) == [(1, True)]
    assert task_ids(days[5]) == [(1, True)]
    assert task_ids(days[2]) == [] and task_ids(days[4]) == []
    assert days[3]["task_min"] == 60


def test_free_time_counts_from_now_today_and_full_day_later():
    days = week([event(1, day_of(2), time(9), time(10))], [task(1, due=day_of(2), mins=90)])
    assert days[1]["free_min"] == 8 * 60
    assert days[2]["free_min"] == 14 * 60 - 80
    assert days[2]["task_min"] == 90


def test_week_endpoint_snaps_to_monday(client, monkeypatch):
    monkeypatch.setattr(clock, "now", lambda: NOW)
    monkeypatch.setattr(clock, "today", lambda: NOW.date())
    client.post("/events", json={"title": "ECE", "date": "2027-01-13", "start_time": "09:30", "end_time": "10:45"})
    client.post("/tasks", json={"title": "Gym", "due_date": "2027-01-12", "duration_min": 60, "repeat": "weekly", "weekdays": [1, 3]})
    result = client.get("/week", params={"start": "2027-01-14"}).json()
    assert result["start"] == "2027-01-11"
    wed = result["days"][2]
    assert [e["title"] for e in wed["timed"]] == ["ECE"]
    thu = result["days"][3]
    assert [(t["title"], t["preview"]) for t in thu["tasks"]] == [("Gym", True)]
    assert client.get("/week").json()["start"] == "2027-01-11"
