import pytest
from fastapi.testclient import TestClient

import db
from main import app

SHIRT = {"name": "Gray tee", "type": "top", "color": "gray", "warmth": 2, "formality": 1}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    with TestClient(app) as c:
        yield c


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
