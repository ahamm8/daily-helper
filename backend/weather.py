import time
from datetime import date

import httpx

import clock
from picker import Weather

ATHENS_GA = (33.9519, -83.3576)
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
NWS_FORECAST_URL = "https://api.weather.gov/gridpoints/FFC/88,99/forecast"
NWS_HEADERS = {"User-Agent": "daily-helper-personal-app", "Accept": "application/geo+json"}
CACHE_SECONDS = 30 * 60

_cache = {"weather": None, "fetched_at": 0.0}


class WeatherUnavailable(Exception):
    pass


def parse_forecast(data: dict) -> Weather:
    daily = data["daily"]
    return Weather(
        high_f=daily["temperature_2m_max"][0],
        low_f=daily["temperature_2m_min"][0],
        precip_pct=daily["precipitation_probability_max"][0] or 0,
    )


def parse_nws(data: dict, today: date) -> Weather:
    periods = [p for p in data["properties"]["periods"] if date.fromisoformat(p["startTime"][:10]) == today]
    if not periods:
        raise ValueError("no forecast periods for today")
    day_temps = [p["temperature"] for p in periods if p["isDaytime"]]
    night_temps = [p["temperature"] for p in periods if not p["isDaytime"]]
    temps = [p["temperature"] for p in periods]
    return Weather(
        high_f=max(day_temps or temps),
        low_f=min(night_temps or temps),
        precip_pct=max((p["probabilityOfPrecipitation"] or {}).get("value") or 0 for p in periods),
    )


def fetch_open_meteo() -> Weather:
    lat, lon = ATHENS_GA
    params = {
        "latitude": lat,
        "longitude": lon,
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "temperature_unit": "fahrenheit",
        "timezone": "America/New_York",
        "forecast_days": 1,
    }
    response = httpx.get(FORECAST_URL, params=params, timeout=10)
    response.raise_for_status()
    return parse_forecast(response.json())


def fetch_nws() -> Weather:
    response = httpx.get(NWS_FORECAST_URL, headers=NWS_HEADERS, timeout=10)
    response.raise_for_status()
    return parse_nws(response.json(), clock.today())


def describe(error: Exception) -> str:
    if isinstance(error, httpx.HTTPStatusError):
        return f"HTTP {error.response.status_code}"
    return type(error).__name__


def fetch_today() -> Weather:
    problems = []
    for name, fetch in (("Open-Meteo", fetch_open_meteo), ("weather.gov", fetch_nws)):
        try:
            return fetch()
        except (httpx.HTTPError, KeyError, ValueError, TypeError) as e:
            problems.append(f"{name}: {describe(e)}")
    raise WeatherUnavailable("; ".join(problems))


def get_today() -> Weather:
    if _cache["weather"] is None or time.time() - _cache["fetched_at"] > CACHE_SECONDS:
        try:
            _cache["weather"] = fetch_today()
            _cache["fetched_at"] = time.time()
        except WeatherUnavailable as e:
            print(f"Weather unavailable: {e}", flush=True)
            if _cache["weather"] is None:
                raise
    return _cache["weather"]
