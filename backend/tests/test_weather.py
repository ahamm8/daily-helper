from weather import parse_forecast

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
