from datetime import datetime, timezone

from clock import to_local


def test_evening_utc_is_still_today_in_athens():
    utc_late = datetime(2026, 12, 13, 1, 30, tzinfo=timezone.utc)
    local = to_local(utc_late)
    assert local.date().isoformat() == "2026-12-12"
    assert local.hour == 20


def test_daylight_saving_offset():
    summer = to_local(datetime(2026, 7, 1, 12, 0, tzinfo=timezone.utc))
    winter = to_local(datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc))
    assert (summer.hour, winter.hour) == (8, 7)
