import pytest

import photo_store
from fake_storage import FakeStorage

SHIRT = {"name": "Grey tee", "type": "top", "color": "gray", "warmth": 3, "formality": 2}
JPEG = b"\xff\xd8\xff fake jpeg"


@pytest.fixture
def store(monkeypatch):
    fake = FakeStorage()
    monkeypatch.setattr(photo_store, "storage", lambda: fake)
    return fake


def upload(client, item_id, data=JPEG, content_type="image/jpeg"):
    return client.post(f"/items/{item_id}/photo", files={"file": ("photo.jpg", data, content_type)})


def test_upload_stores_file_and_returns_link(client, store):
    item = client.post("/items", json=SHIRT).json()
    assert item["photo_url"] is None
    r = upload(client, item["id"])
    assert r.status_code == 200
    [path] = store.files
    assert path.startswith(f"items/{item['id']}-") and path.endswith(".jpg")
    assert r.json()["photo_url"] == f"https://storage.test/{path}?token=abc"
    assert client.get("/items").json()[0]["photo_url"] == r.json()["photo_url"]


def test_replacing_photo_deletes_old_file(client, store):
    item_id = client.post("/items", json=SHIRT).json()["id"]
    upload(client, item_id)
    first = set(store.files)
    upload(client, item_id)
    assert len(store.files) == 1 and set(store.files) != first


def test_delete_photo_and_delete_item_clean_up(client, store):
    item_id = client.post("/items", json=SHIRT).json()["id"]
    upload(client, item_id)
    assert client.delete(f"/items/{item_id}/photo").status_code == 204
    assert store.files == {} and client.get("/items").json()[0]["photo_url"] is None
    upload(client, item_id)
    client.delete(f"/items/{item_id}")
    assert store.files == {}


def test_rejects_wrong_type_and_big_files(client, store, monkeypatch):
    item_id = client.post("/items", json=SHIRT).json()["id"]
    assert upload(client, item_id, content_type="image/gif").status_code == 415
    monkeypatch.setattr(photo_store, "MAX_BYTES", 10)
    assert upload(client, item_id).status_code == 413
    assert store.files == {}


def test_missing_item_is_404(client, store):
    assert upload(client, 999).status_code == 404


def test_not_configured_is_503(client, monkeypatch):
    monkeypatch.setattr(photo_store, "storage", lambda: None)
    item_id = client.post("/items", json=SHIRT).json()["id"]
    assert upload(client, item_id).status_code == 503
    assert client.get("/items").json()[0]["photo_url"] is None


def test_outfit_links_signed_in_one_call(client, store, monkeypatch):
    import weather
    from picker import Weather
    monkeypatch.setattr(weather, "get_today", lambda: Weather(74, 62, 10))
    ids = [
        client.post("/items", json=SHIRT).json()["id"],
        client.post("/items", json={**SHIRT, "name": "Jeans", "type": "bottom", "color": "denim"}).json()["id"],
        client.post("/items", json={**SHIRT, "name": "Sneakers", "type": "shoes", "color": "white"}).json()["id"],
    ]
    for item_id in ids:
        upload(client, item_id)
    store.link_calls = 0
    picks = client.get("/outfit").json()["picks"]
    assert len(picks) == 3 and all(p["item"]["photo_url"] for p in picks)
    assert store.link_calls == 1
