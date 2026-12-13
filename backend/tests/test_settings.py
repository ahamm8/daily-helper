def test_defaults(client):
    assert client.get("/settings").json() == {
        "work_start": "08:00:00", "work_end": "22:00:00", "buffer_min": 10,
        "notify_on": True, "notify_mon_thu": "06:00:00", "notify_fri_sun": "09:00:00",
    }


def test_save_and_reload(client):
    body = {"work_start": "09:30", "work_end": "21:00", "buffer_min": 5}
    saved = client.put("/settings", json=body).json()
    assert (saved["work_start"], saved["work_end"], saved["buffer_min"]) == ("09:30:00", "21:00:00", 5)
    assert client.get("/settings").json()["work_start"] == "09:30:00"
    client.put("/settings", json={**body, "buffer_min": 15})
    assert client.get("/settings").json()["buffer_min"] == 15


def test_validation(client):
    assert client.put("/settings", json={"work_start": "22:00", "work_end": "08:00", "buffer_min": 10}).status_code == 422
    assert client.put("/settings", json={"work_start": "08:00", "work_end": "22:00", "buffer_min": 90}).status_code == 422


def test_notification_settings_round_trip(client):
    body = {**client.get("/settings").json(), "notify_on": False, "notify_mon_thu": "06:30", "notify_fri_sun": "10:00"}
    client.put("/settings", json=body)
    saved = client.get("/settings").json()
    assert (saved["notify_on"], saved["notify_mon_thu"], saved["notify_fri_sun"]) == (False, "06:30:00", "10:00:00")
