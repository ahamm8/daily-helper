from datetime import date

import httpx
import pytest

import weather
from picker import Weather
from weather import parse_forecast, parse_nws

SAMPLE = {
    "timezone": "America/New_York",
    "daily_units": {"temperature_2m_max": "°F", "temperature_2m_min": "°F", "precipitation_probability_max": "%"},
    "daily": {
        "time": ["2026-12-12"],
        "temperature_2m_max": [56.2],
        "temperature_2m_min": [31.2],
        "precipitation_probability_max": [1],
    },
}


def test_parse_forecast():
    w = parse_forecast(SAMPLE)
    assert (w.high_f, w.low_f, w.precip_pct) == (56.2, 31.2, 1)


def test_missing_precip_counts_as_zero():
    data = {"daily": {**SAMPLE["daily"], "precipitation_probability_max": [None]}}
    assert parse_forecast(data).precip_pct == 0


NWS_AFTERNOON = {"properties": {"periods": [
    {"startTime": "2026-12-13T15:00:00-05:00", "isDaytime": True, "temperature": 59, "probabilityOfPrecipitation": {"value": 53}},
    {"startTime": "2026-12-13T18:00:00-05:00", "isDaytime": False, "temperature": 55, "probabilityOfPrecipitation": {"value": 98}},
    {"startTime": "2026-12-14T06:00:00-05:00", "isDaytime": True, "temperature": 68, "probabilityOfPrecipitation": {"value": 71}},
]}}


def test_parse_nws_uses_only_todays_periods():
    w = parse_nws(NWS_AFTERNOON, date(2026, 12, 13))
    assert (w.high_f, w.low_f, w.precip_pct) == (59, 55, 98)


def test_parse_nws_evening_has_only_night_period():
    evening = {"properties": {"periods": NWS_AFTERNOON["properties"]["periods"][1:]}}
    w = parse_nws(evening, date(2026, 12, 13))
    assert (w.high_f, w.low_f, w.precip_pct) == (55, 55, 98)


def test_parse_nws_missing_precip_is_zero():
    data = {"properties": {"periods": [
        {"startTime": "2026-12-13T06:00:00-05:00", "isDaytime": True, "temperature": 60, "probabilityOfPrecipitation": {"value": None}},
    ]}}
    assert parse_nws(data, date(2026, 12, 13)).precip_pct == 0


def fail(status):
    def fetch():
        request = httpx.Request("GET", "https://example.test")
        raise httpx.HTTPStatusError("boom", request=request, response=httpx.Response(status, request=request))
    return fetch


def test_falls_back_to_weather_gov(monkeypatch):
    monkeypatch.setattr(weather, "fetch_open_meteo", fail(429))
    monkeypatch.setattr(weather, "fetch_nws", lambda: Weather(60, 40, 10))
    assert weather.fetch_today() == Weather(60, 40, 10)


def test_both_down_reports_each_reason(monkeypatch):
    monkeypatch.setattr(weather, "fetch_open_meteo", fail(429))
    monkeypatch.setattr(weather, "fetch_nws", fail(503))
    with pytest.raises(weather.WeatherUnavailable, match="Open-Meteo: HTTP 429; weather.gov: HTTP 503"):
        weather.fetch_today()


def test_stale_weather_used_when_both_down(monkeypatch):
    monkeypatch.setattr(weather, "_cache", {"weather": Weather(50, 30, 0), "fetched_at": 0.0})
    monkeypatch.setattr(weather, "fetch_open_meteo", fail(429))
    monkeypatch.setattr(weather, "fetch_nws", fail(503))
    assert weather.get_today() == Weather(50, 30, 0)
