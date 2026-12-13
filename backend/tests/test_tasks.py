from datetime import datetime

import pytest

import clock

SUN = 6


@pytest.fixture
def now(monkeypatch):
    def set_now(text):
        monkeypatch.setattr(clock, "now", lambda: datetime.fromisoformat(text))
    set_now("2027-01-12T09:00")
    return set_now


def test_defaults(client):
    task = client.post("/tasks", json={"title": "Read chapter 3"}).json()
    assert task["due_date"] is None and task["due_time"] is None
    assert (task["duration_min"], task["priority"], task["repeat"], task["done"]) == (30, 2, "none", False)


def test_due_time_defaults_to_end_of_day(client):
    task = client.post("/tasks", json={"title": "Lab report", "due_date": "2027-01-15"}).json()
    assert task["due_time"] == "23:59:00"
    timed = client.post("/tasks", json={"title": "Quiz", "due_date": "2027-01-15", "due_time": "15:00"}).json()
    assert timed["due_time"] == "15:00:00"


def test_validation(client):
    bad = [
        {"title": ""},
        {"title": "x", "priority": 4},
        {"title": "x", "duration_min": 0},
        {"title": "x", "repeat": "daily"},
        {"title": "x", "due_date": "2027-01-15", "repeat": "weekly"},
    ]
    for body in bad:
        assert client.post("/tasks", json=body).status_code == 422, body


def test_list_orders_by_due_and_hides_done(client, now):
    client.post("/tasks", json={"title": "No date"})
    client.post("/tasks", json={"title": "Later", "due_date": "2027-01-20"})
    client.post("/tasks", json={"title": "Sooner", "due_date": "2027-01-13", "due_time": "08:00"})
    client.post("/tasks", json={"title": "Done one", "due_date": "2027-01-10"})
    done_id = client.get("/tasks").json()[0]["id"]
    client.post(f"/tasks/{done_id}/complete")
    assert [t["title"] for t in client.get("/tasks").json()] == ["Sooner", "Later", "No date"]
    assert len(client.get("/tasks", params={"include_done": True}).json()) == 4


def test_complete_one_off(client, now):
    task = client.post("/tasks", json={"title": "Email TA"}).json()
    done = client.post(f"/tasks/{task['id']}/complete").json()
    assert done["done"] is True and done["done_at"] == "2027-01-12T09:00:00"
    reopened = client.post(f"/tasks/{task['id']}/reopen").json()
    assert reopened["done"] is False and reopened["done_at"] is None


def test_complete_recurring_rolls_forward(client, now):
    task = client.post("/tasks", json={
        "title": "Laundry", "due_date": "2027-01-10", "repeat": "weekly", "weekdays": [SUN],
    }).json()
    now("2027-01-12T18:00")
    rolled = client.post(f"/tasks/{task['id']}/complete").json()
    assert rolled["due_date"] == "2027-01-17"
    assert rolled["done"] is False


def test_edit_and_delete(client):
    task = client.post("/tasks", json={"title": "Draft"}).json()
    edited = client.put(f"/tasks/{task['id']}", json={"title": "Final", "priority": 3}).json()
    assert (edited["title"], edited["priority"]) == ("Final", 3)
    assert client.delete(f"/tasks/{task['id']}").status_code == 204
    assert client.delete(f"/tasks/{task['id']}").status_code == 404
    assert client.post(f"/tasks/{task['id']}/complete").status_code == 404
