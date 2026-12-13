import pytest

import clock
import weather
from picker import Weather

SHIRT = {"name": "Gray tee", "type": "top", "color": "gray", "warmth": 2, "formality": 1}


def test_add_and_list(client):
    r = client.post("/items", json=SHIRT)
    assert r.status_code == 201
    item = r.json()
    assert item["id"] == 1
    assert item["rain_ok"] is False and item["clean"] is True and item["last_worn"] is None
    assert client.get("/items").json() == [item]


def test_color_is_normalized_and_validated(client):
    assert client.post("/items", json={**SHIRT, "color": " Navy "}).json()["color"] == "navy"
    assert client.post("/items", json={**SHIRT, "color": "chartreuse"}).status_code == 422


def test_rejects_bad_warmth_and_type(client):
    assert client.post("/items", json={**SHIRT, "warmth": 6}).status_code == 422
    assert client.post("/items", json={**SHIRT, "type": "hat"}).status_code == 422


def test_update(client):
    item_id = client.post("/items", json=SHIRT).json()["id"]
    r = client.put(f"/items/{item_id}", json={**SHIRT, "name": "Charcoal tee", "last_worn": "2026-12-01"})
    assert r.status_code == 200
    assert r.json()["name"] == "Charcoal tee"
    assert r.json()["last_worn"] == "2026-12-01"
    assert client.put("/items/999", json=SHIRT).status_code == 404


def test_delete(client):
    item_id = client.post("/items", json=SHIRT).json()["id"]
    assert client.delete(f"/items/{item_id}").status_code == 204
    assert client.get("/items").json() == []
    assert client.delete(f"/items/{item_id}").status_code == 404


def add(client, **overrides):
    return client.post("/items", json={**SHIRT, "warmth": 3, "formality": 2, **overrides}).json()["id"]


@pytest.fixture
def mild(monkeypatch):
    monkeypatch.setattr(weather, "get_today", lambda: Weather(74, 62, 10))


def test_outfit_and_reroll(client, mild):
    add(client, name="Tee A")
    add(client, name="Tee B")
    add(client, type="bottom", name="Jeans", color="denim")
    add(client, type="shoes", name="Sneakers", color="white")

    first = client.get("/outfit").json()
    assert first["formality"] == "casual"
    assert first["formality_reason"] == "No classes today"
    assert first["total"] == 2
    assert [p["item"]["type"] for p in first["picks"]] == ["top", "bottom", "shoes"]
    assert all(p["reason"] for p in first["picks"])

    second = client.get("/outfit", params={"rank": 1}).json()
    assert second["picks"][0]["item"]["name"] != first["picks"][0]["item"]["name"]
    wrapped = client.get("/outfit", params={"rank": 2}).json()
    assert wrapped["rank"] == 0


def test_outfit_with_empty_wardrobe_explains(client, mild):
    body = client.get("/outfit", params={"formality": "dressy"}).json()
    assert body["picks"] == [] and body["total"] == 0
    assert body["notes"]


def test_bad_formality_rejected(client, mild):
    assert client.get("/outfit", params={"formality": "pajamas"}).status_code == 422


def test_wear_then_laundry(client):
    top = add(client)
    shoes = add(client, type="shoes", name="Sneakers")
    assert client.post("/outfit/wear", json={"item_ids": [top, shoes]}).json() == {"updated": 2}

    items = {i["id"]: i for i in client.get("/items").json()}
    assert items[top]["last_worn"] == clock.today().isoformat()
    assert items[top]["clean"] is False
    assert items[shoes]["clean"] is True

    assert client.post("/laundry").json() == {"cleaned": 1}
    assert all(i["clean"] for i in client.get("/items").json())


def test_health_is_public_and_checks_db(client, monkeypatch):
    monkeypatch.setenv("API_KEY", "secret")
    assert client.get("/").json() == {"status": "ok"}


def test_api_key_required_when_set(client, monkeypatch):
    monkeypatch.setenv("API_KEY", "secret")
    assert client.get("/items").status_code == 401
    assert client.get("/items", headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.get("/items", headers={"X-API-Key": "secret"}).status_code == 200


def test_outfit_reports_what_was_worn_today(client, mild):
    shirt = add(client, name="Grey tee")
    assert client.get("/outfit").json()["worn_today"] == []
    client.post("/outfit/wear", json={"item_ids": [shirt]})
    worn = client.get("/outfit").json()["worn_today"]
    assert [i["name"] for i in worn] == ["Grey tee"]
