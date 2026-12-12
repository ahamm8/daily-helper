import time

import httpx

from picker import Weather

ATHENS_GA = (33.9519, -83.3576)
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
CACHE_SECONDS = 30 * 60

_cache = {"weather": None, "fetched_at": 0.0}


def parse_forecast(data: dict) -> Weather:
    daily = data["daily"]
    return Weather(
        high_f=daily["temperature_2m_max"][0],
        low_f=daily["temperature_2m_min"][0],
        precip_pct=daily["precipitation_probability_max"][0] or 0,
    )


def fetch_today() -> Weather:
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


def get_today() -> Weather:
    if _cache["weather"] is None or time.time() - _cache["fetched_at"] > CACHE_SECONDS:
        _cache["weather"] = fetch_today()
        _cache["fetched_at"] = time.time()
    return _cache["weather"]
