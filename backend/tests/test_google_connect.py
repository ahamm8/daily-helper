from datetime import datetime, timedelta
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

import clock
import google_api
import google_store

NOW = datetime(2027, 1, 12, 9, 0)


@pytest.fixture
def google_env(monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "cid")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "secret")
    monkeypatch.setenv("GOOGLE_REDIRECT_URI", "https://server/google/callback")
    monkeypatch.setenv("TOKEN_KEY", "test-key")
    monkeypatch.setattr(clock, "now", lambda: NOW)
    calls = []

    def handle(request):
        calls.append(request)
        if request.url.path == "/revoke":
            return httpx.Response(200)
        return httpx.Response(200, json={"access_token": "a", "refresh_token": "refresh-xyz"})

    monkeypatch.setattr(google_api, "http_client", lambda: httpx.Client(transport=httpx.MockTransport(handle)))
    return calls


def start(client):
    url = client.post("/google/connect").json()["url"]
    return parse_qs(urlparse(url).query)["state"][0]


def test_not_configured(client):
    assert client.post("/google/connect").status_code == 503
    assert client.get("/google/status").json()["configured"] is False


def test_full_connect_flow_stores_encrypted_token(client, google_env):
    state = start(client)
    r = client.get("/google/callback", params={"state": state, "code": "auth-code"})
    assert r.status_code == 200 and "Connected" in r.text
    assert b"code=auth-code" in google_env[0].content
    assert google_store.get_row()["refresh_token"] != "refresh-xyz"
    assert google_store.refresh_token() == "refresh-xyz"
    status = client.get("/google/status").json()
    assert status["connected"] is True and status["configured"] is True


def test_wrong_state_rejected(client, google_env):
    start(client)
    r = client.get("/google/callback", params={"state": "forged", "code": "auth-code"})
    assert r.status_code == 400
    assert google_store.refresh_token() is None


def test_state_is_single_use(client, google_env):
    state = start(client)
    client.get("/google/callback", params={"state": state, "code": "auth-code"})
    assert client.get("/google/callback", params={"state": state, "code": "again"}).status_code == 400


def test_expired_state_rejected(client, google_env, monkeypatch):
    state = start(client)
    monkeypatch.setattr(clock, "now", lambda: NOW + timedelta(minutes=11))
    assert client.get("/google/callback", params={"state": state, "code": "c"}).status_code == 400


def test_denied_access(client, google_env):
    state = start(client)
    r = client.get("/google/callback", params={"state": state, "error": "access_denied"})
    assert r.status_code == 400 and "Not connected" in r.text


def test_callback_is_public_but_connect_needs_key(client, google_env, monkeypatch):
    monkeypatch.setenv("API_KEY", "k")
    assert client.post("/google/connect").status_code == 401
    assert client.get("/google/callback", params={"state": "x"}).status_code == 400


def test_disconnect_revokes_and_clears(client, google_env):
    state = start(client)
    client.get("/google/callback", params={"state": state, "code": "auth-code"})
    assert client.post("/google/disconnect").json() == {"connected": False}
    assert google_env[-1].url.path == "/revoke"
    assert client.get("/google/status").json()["connected"] is False
