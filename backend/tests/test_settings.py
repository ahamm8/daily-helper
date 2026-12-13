def test_defaults(client):
    assert client.get("/settings").json() == {"work_start": "08:00:00", "work_end": "22:00:00", "buffer_min": 10}


def test_save_and_reload(client):
    body = {"work_start": "09:30", "work_end": "21:00", "buffer_min": 5}
    assert client.put("/settings", json=body).json() == {"work_start": "09:30:00", "work_end": "21:00:00", "buffer_min": 5}
    assert client.get("/settings").json()["work_start"] == "09:30:00"
    client.put("/settings", json={**body, "buffer_min": 15})
    assert client.get("/settings").json()["buffer_min"] == 15


def test_validation(client):
    assert client.put("/settings", json={"work_start": "22:00", "work_end": "08:00", "buffer_min": 10}).status_code == 422
    assert client.put("/settings", json={"work_start": "08:00", "work_end": "22:00", "buffer_min": 90}).status_code == 422
