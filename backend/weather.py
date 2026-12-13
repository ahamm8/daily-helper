import time
from datetime import date

import httpx

import clock
from picker import Weather

ATHENS_GA = (33.9519, -83.3576)
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
NWS_FORECAST_URL = "https://api.weather.gov/gridpoints/FFC/88,99/forecast"
NWS_HEADERS = {"User-Agent": "daily-helper-personal-app", "Accept": "application/geo+json"}
FORECAST_DAYS = 7
CACHE_SECONDS = 30 * 60

Forecast = dict[date, Weather]

_cache = {"forecast": None, "fetched_at": 0.0}


class WeatherUnavailable(Exception):
    pass


def parse_forecast(data: dict) -> Forecast:
    daily = data["daily"]
    return {
        date.fromisoformat(day): Weather(high_f=high, low_f=low, precip_pct=rain or 0)
        for day, high, low, rain in zip(
            daily["time"],
            daily["temperature_2m_max"],
            daily["temperature_2m_min"],
            daily["precipitation_probability_max"],
        )
    }


def nws_day(periods: list[dict]) -> Weather:
    day_temps = [p["temperature"] for p in periods if p["isDaytime"]]
    night_temps = [p["temperature"] for p in periods if not p["isDaytime"]]
    temps = [p["temperature"] for p in periods]
    return Weather(
        high_f=max(day_temps or temps),
        low_f=min(night_temps or temps),
        precip_pct=max((p["probabilityOfPrecipitation"] or {}).get("value") or 0 for p in periods),
    )


def parse_nws(data: dict) -> Forecast:
    by_day = {}
    for period in data["properties"]["periods"]:
        by_day.setdefault(date.fromisoformat(period["startTime"][:10]), []).append(period)
    return {day: nws_day(periods) for day, periods in by_day.items()}


def fetch_open_meteo() -> Forecast:
    lat, lon = ATHENS_GA
    params = {
        "latitude": lat,
        "longitude": lon,
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        "temperature_unit": "fahrenheit",
        "timezone": "America/New_York",
        "forecast_days": FORECAST_DAYS,
    }
    response = httpx.get(FORECAST_URL, params=params, timeout=10)
    response.raise_for_status()
    return parse_forecast(response.json())


def fetch_nws() -> Forecast:
    response = httpx.get(NWS_FORECAST_URL, headers=NWS_HEADERS, timeout=10)
    response.raise_for_status()
    return parse_nws(response.json())


def describe(error: Exception) -> str:
    if isinstance(error, httpx.HTTPStatusError):
        return f"HTTP {error.response.status_code}"
    return type(error).__name__


def fetch_forecast() -> Forecast:
    problems = []
    for name, fetch in (("Open-Meteo", fetch_open_meteo), ("weather.gov", fetch_nws)):
        try:
            forecast = fetch()
            if clock.today() not in forecast:
                raise ValueError("no forecast for today")
            return forecast
        except (httpx.HTTPError, KeyError, ValueError, TypeError) as e:
            problems.append(f"{name}: {describe(e)}")
    raise WeatherUnavailable("; ".join(problems))


def get_forecast() -> Forecast:
    if _cache["forecast"] is None or time.time() - _cache["fetched_at"] > CACHE_SECONDS:
        try:
            _cache["forecast"] = fetch_forecast()
            _cache["fetched_at"] = time.time()
        except WeatherUnavailable as e:
            print(f"Weather unavailable: {e}", flush=True)
            if _cache["forecast"] is None:
                raise
    return _cache["forecast"]


def get_today() -> Weather:
    forecast = get_forecast()
    today = clock.today()
    if today not in forecast:
        raise WeatherUnavailable("no forecast for today")
    return forecast[today]
