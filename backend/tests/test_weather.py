from datetime import date

import httpx
import pytest

import clock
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


DEC_12 = date(2026, 12, 12)
DEC_13 = date(2026, 12, 13)


@pytest.fixture
def dec_13(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: DEC_13)


def test_parse_forecast():
    assert parse_forecast(SAMPLE) == {DEC_12: Weather(56.2, 31.2, 1)}


def test_parse_forecast_multiple_days():
    data = {"daily": {
        "time": ["2026-12-12", "2026-12-13"],
        "temperature_2m_max": [56.2, 60.0],
        "temperature_2m_min": [31.2, 40.0],
        "precipitation_probability_max": [1, None],
    }}
    assert parse_forecast(data) == {DEC_12: Weather(56.2, 31.2, 1), DEC_13: Weather(60.0, 40.0, 0)}


NWS = {"properties": {"periods": [
    {"startTime": "2026-12-13T15:00:00-05:00", "isDaytime": True, "temperature": 59, "probabilityOfPrecipitation": {"value": 53}},
    {"startTime": "2026-12-13T18:00:00-05:00", "isDaytime": False, "temperature": 55, "probabilityOfPrecipitation": {"value": 98}},
    {"startTime": "2026-12-14T06:00:00-05:00", "isDaytime": True, "temperature": 68, "probabilityOfPrecipitation": {"value": 71}},
    {"startTime": "2026-12-14T18:00:00-05:00", "isDaytime": False, "temperature": 47, "probabilityOfPrecipitation": {"value": None}},
]}}


def test_parse_nws_groups_periods_by_day():
    assert parse_nws(NWS) == {
        DEC_13: Weather(59, 55, 98),
        date(2026, 12, 14): Weather(68, 47, 71),
    }


def test_parse_nws_evening_has_only_night_period():
    evening = {"properties": {"periods": NWS["properties"]["periods"][1:2]}}
    assert parse_nws(evening) == {DEC_13: Weather(55, 55, 98)}


def fail(status):
    def fetch():
        request = httpx.Request("GET", "https://example.test")
        raise httpx.HTTPStatusError("boom", request=request, response=httpx.Response(status, request=request))
    return fetch


def test_falls_back_to_weather_gov(monkeypatch, dec_13):
    monkeypatch.setattr(weather, "fetch_open_meteo", fail(429))
    monkeypatch.setattr(weather, "fetch_nws", lambda: {DEC_13: Weather(60, 40, 10)})
    assert weather.fetch_forecast() == {DEC_13: Weather(60, 40, 10)}


def test_forecast_without_today_counts_as_failure(monkeypatch, dec_13):
    monkeypatch.setattr(weather, "fetch_open_meteo", lambda: {DEC_12: Weather(1, 1, 1)})
    monkeypatch.setattr(weather, "fetch_nws", lambda: {DEC_13: Weather(60, 40, 10)})
    assert weather.fetch_forecast() == {DEC_13: Weather(60, 40, 10)}


def test_both_down_reports_each_reason(monkeypatch, dec_13):
    monkeypatch.setattr(weather, "fetch_open_meteo", fail(429))
    monkeypatch.setattr(weather, "fetch_nws", fail(503))
    with pytest.raises(weather.WeatherUnavailable, match="Open-Meteo: HTTP 429; weather.gov: HTTP 503"):
        weather.fetch_forecast()


def test_stale_forecast_used_when_both_down(monkeypatch, dec_13):
    monkeypatch.setattr(weather, "_cache", {"forecast": {DEC_13: Weather(50, 30, 0)}, "fetched_at": 0.0})
    monkeypatch.setattr(weather, "fetch_open_meteo", fail(429))
    monkeypatch.setattr(weather, "fetch_nws", fail(503))
    assert weather.get_today() == Weather(50, 30, 0)
