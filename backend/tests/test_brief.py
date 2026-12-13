from datetime import date, datetime, time, timedelta

from brief import GENERIC_BODY, build_brief, build_briefs, first_up, send_time, todo_counts, todo_line
from picker import Weather

MON = date(2026, 12, 14)
FRI = date(2026, 12, 18)
SIX, NINE = time(6), time(9)
MON_6AM = datetime(2026, 12, 14, 6)


def task(title="T", due=None, due_time=time(23, 59), repeat="none", weekdays=(), done=False):
    return {"title": title, "due_date": due, "due_time": due_time if due else None,
            "repeat": repeat, "weekdays": list(weekdays), "done": done}


def event(title, start=None, all_day=False):
    return {"title": title, "start_time": start, "all_day": all_day}


def test_send_time_weekday_vs_fri_sun():
    assert send_time(MON, SIX, NINE) == datetime(2026, 12, 14, 6)
    assert send_time(date(2026, 12, 17), SIX, NINE) == datetime(2026, 12, 17, 6)
    assert send_time(FRI, SIX, NINE) == datetime(2026, 12, 18, 9)
    assert send_time(date(2026, 12, 20), SIX, NINE) == datetime(2026, 12, 20, 9)


def test_todo_counts():
    tasks = [
        task("HW", due=date(2026, 12, 13)),
        task("Quiz", due=MON, due_time=time(5, 0)),
        task("Read", due=MON),
        task("Later", due=date(2026, 12, 16)),
        task("Someday"),
        task("Old", due=date(2026, 12, 10), done=True),
    ]
    assert todo_counts(tasks, MON, MON_6AM) == (4, 2)


def test_missed_routine_counts_only_on_its_next_day():
    gym = task("Gym", due=date(2026, 12, 12), repeat="weekly", weekdays=[0, 2])
    assert todo_counts([gym], MON, MON_6AM) == (1, 0)
    assert todo_counts([gym], date(2026, 12, 15), datetime(2026, 12, 15, 6)) == (0, 0)


def test_first_up():
    assert first_up([event("Lab", time(13, 0)), event("ECE 2020", time(9, 30))]) == "First up: ECE 2020 at 9:30 AM"
    assert first_up([event("Holiday", all_day=True)]) == "All day: Holiday"
    assert first_up([]) == "Nothing on your calendar"


def test_todo_line():
    assert todo_line(0, 0) == "No to-dos"
    assert todo_line(1, 0) == "1 to-do"
    assert todo_line(3, 1) == "3 to-dos (1 overdue)"


def test_build_brief():
    brief = build_brief(MON, MON_6AM, Weather(67.6, 47.2, 71), [event("ECE 2020", time(9, 30))],
                        [task(due=MON), task(due=date(2026, 12, 13))], detailed=True)
    assert brief["title"] == "Mon, Dec 14"
    assert brief["body"] == "68°/47° · 71% rain\nFirst up: ECE 2020 at 9:30 AM · 2 to-dos (1 overdue)"


def test_build_brief_without_weather_or_detail():
    assert build_brief(MON, MON_6AM, None, [], [], detailed=True)["body"] == "Nothing on your calendar · No to-dos"
    assert build_brief(MON, MON_6AM, None, [], [], detailed=False)["body"] == GENERIC_BODY


def test_brief_endpoint(client, monkeypatch):
    import clock
    import weather
    now = datetime(2026, 12, 14, 7, 0)
    monkeypatch.setattr(clock, "now", lambda: now)
    monkeypatch.setattr(clock, "today", lambda: now.date())
    monkeypatch.setattr(weather, "get_forecast", lambda: {date(2026, 12, 15): Weather(60, 40, 20)})
    client.post("/events", json={"title": "ECE 2020", "date": "2026-12-15", "start_time": "09:30", "end_time": "10:45"})
    client.post("/tasks", json={"title": "HW", "due_date": "2026-12-15"})
    result = client.get("/brief").json()
    assert result["enabled"] is True
    briefs = result["briefs"]
    assert [b["send_at"] for b in briefs] == [
        "2026-12-15T06:00:00", "2026-12-16T06:00:00", "2026-12-17T06:00:00",
        "2026-12-18T09:00:00", "2026-12-19T09:00:00", "2026-12-20T09:00:00",
    ]
    assert briefs[0]["title"] == "Tue, Dec 15"
    assert briefs[0]["body"] == "60°/40° · 20% rain\nFirst up: ECE 2020 at 9:30 AM · 1 to-do"
    assert briefs[1]["body"] == "Nothing on your calendar · 1 to-do (1 overdue)"
    assert briefs[2]["body"] == GENERIC_BODY


def test_brief_includes_today_if_not_sent_yet(client, monkeypatch):
    import clock
    import weather
    now = datetime(2026, 12, 14, 5, 0)
    monkeypatch.setattr(clock, "now", lambda: now)
    monkeypatch.setattr(clock, "today", lambda: now.date())
    monkeypatch.setattr(weather, "get_forecast", lambda: {})
    briefs = client.get("/brief").json()["briefs"]
    assert briefs[0]["send_at"] == "2026-12-14T06:00:00" and len(briefs) == 7


def test_build_briefs_skips_sent_and_details_two_days():
    briefs = build_briefs(MON, datetime(2026, 12, 14, 7), {}, [], [], SIX, NINE)
    assert [b["date"] for b in briefs] == [MON + timedelta(days=i) for i in range(1, 7)]
    assert [b["body"] == GENERIC_BODY for b in briefs] == [False, False, True, True, True, True]
