TUE, THU = 1, 3

CLASS = {
    "title": "ECE 2020",
    "date": "2027-01-12",
    "start_time": "09:30",
    "end_time": "10:45",
    "category": "class",
    "repeat": "weekly",
    "weekdays": [TUE, THU],
    "until": "2027-01-28",
}
JAN = {"start": "2027-01-01", "end": "2027-01-31"}


def all_events(client):
    return client.get("/events", params=JAN).json()


def make_class(client):
    return client.post("/events", json=CLASS).json()


def test_single_event(client):
    body = {"title": "Dentist", "date": "2027-01-14", "start_time": "14:00", "end_time": "15:00"}
    created = client.post("/events", json=body).json()
    assert len(created) == 1
    assert created[0]["series_id"] is None and created[0]["repeat"] == "none"


def test_series_creates_every_occurrence(client):
    created = make_class(client)
    assert [e["date"][-2:] for e in created] == ["12", "14", "19", "21", "26", "28"]
    assert {e["series_id"] for e in created} == {created[0]["series_id"]}
    assert created[0]["weekdays"] == [TUE, THU]
    assert created[0]["start_time"] == "09:30:00"


def test_list_by_range_sorted(client):
    make_class(client)
    client.post("/events", json={"title": "Holiday", "date": "2027-01-14", "all_day": True})
    on_14th = client.get("/events", params={"start": "2027-01-14", "end": "2027-01-14"}).json()
    assert [e["title"] for e in on_14th] == ["Holiday", "ECE 2020"]


def test_validation(client):
    bad = [
        {**CLASS, "until": None},
        {**CLASS, "until": "2028-06-01"},
        {**CLASS, "end_time": "09:00"},
        {**CLASS, "start_time": None},
        {**CLASS, "weekdays": []},
        {**CLASS, "weekdays": [9]},
    ]
    for body in bad:
        assert client.post("/events", json=body).status_code == 422, body


def test_edit_this_only(client):
    events = make_class(client)
    second = events[1]["id"]
    r = client.put(f"/events/{second}", params={"scope": "this"}, json={**CLASS, "date": "2027-01-14", "start_time": "13:00", "end_time": "14:15"})
    assert r.status_code == 204
    times = {e["id"]: e["start_time"] for e in all_events(client)}
    assert times[second] == "13:00:00"
    assert list(times.values()).count("09:30:00") == 5


def test_edit_following_splits_series(client):
    events = make_class(client)
    fourth = events[3]
    r = client.put(f"/events/{fourth['id']}", params={"scope": "following"},
                   json={**CLASS, "date": fourth["date"], "title": "ECE 2020 (new room)"})
    assert r.status_code == 204
    after = all_events(client)
    assert [e["title"] for e in after] == ["ECE 2020"] * 3 + ["ECE 2020 (new room)"] * 3
    old_series, new_series = after[0]["series_id"], after[3]["series_id"]
    assert old_series != new_series
    assert after[0]["until"] == "2027-01-20"


def test_edit_all_changes_rule(client):
    events = make_class(client)
    r = client.put(f"/events/{events[2]['id']}", params={"scope": "all"},
                   json={**CLASS, "date": events[2]["date"], "weekdays": [0, 2]})
    assert r.status_code == 204
    dates = [e["date"][-2:] for e in all_events(client)]
    assert dates == ["13", "18", "20", "25", "27"]


def test_edit_all_overwrites_single_edits(client):
    events = make_class(client)
    client.put(f"/events/{events[1]['id']}", params={"scope": "this"}, json={**CLASS, "title": "Moved"})
    client.put(f"/events/{events[0]['id']}", params={"scope": "all"}, json={**CLASS, "title": "Renamed"})
    assert {e["title"] for e in all_events(client)} == {"Renamed"}


def test_single_event_made_repeating(client):
    one = client.post("/events", json={**CLASS, "repeat": "none"}).json()[0]
    client.put(f"/events/{one['id']}", json=CLASS)
    assert len(all_events(client)) == 6


def test_delete_scopes(client):
    events = make_class(client)
    assert client.delete(f"/events/{events[0]['id']}", params={"scope": "this"}).status_code == 204
    assert len(all_events(client)) == 5
    assert client.delete(f"/events/{events[3]['id']}", params={"scope": "following"}).status_code == 204
    assert [e["date"][-2:] for e in all_events(client)] == ["14", "19"]
    assert client.delete(f"/events/{events[1]['id']}", params={"scope": "all"}).status_code == 204
    assert all_events(client) == []
    assert client.delete(f"/events/{events[1]['id']}").status_code == 404


def test_requires_api_key(client, monkeypatch):
    monkeypatch.setenv("API_KEY", "secret")
    assert client.get("/events", params=JAN).status_code == 401
