from datetime import date

import pytest

from recurrence import catch_up, first_occurrence, next_due, occurrence_dates

MON, TUE, WED, THU, FRI, SAT, SUN = range(7)
JAN_12 = date(2027, 1, 12)  # a Tuesday


def test_no_repeat_is_single_date():
    assert occurrence_dates(JAN_12, "none", None) == [JAN_12]


def test_daily():
    dates = occurrence_dates(JAN_12, "daily", date(2027, 1, 15))
    assert [d.day for d in dates] == [12, 13, 14, 15]


def test_weekdays_skip_weekend():
    dates = occurrence_dates(date(2027, 1, 15), "weekdays", date(2027, 1, 19))
    assert [d.day for d in dates] == [15, 18, 19]


def test_weekly_tue_thu_class():
    dates = occurrence_dates(JAN_12, "weekly", date(2027, 1, 26), [TUE, THU])
    assert [d.day for d in dates] == [12, 14, 19, 21, 26]


def test_weekly_starts_on_first_matching_day():
    dates = occurrence_dates(JAN_12, "weekly", date(2027, 1, 20), [MON, WED])
    assert [d.day for d in dates] == [13, 18, 20]


def test_monthly_skips_short_months():
    dates = occurrence_dates(date(2027, 1, 31), "monthly", date(2027, 5, 31))
    assert [(d.month, d.day) for d in dates] == [(1, 31), (3, 31), (5, 31)]


def test_semester_count():
    dates = occurrence_dates(JAN_12, "weekly", date(2027, 5, 4), [TUE, THU])
    assert len(dates) == 33
    assert dates[-1] == date(2027, 5, 4)


@pytest.mark.parametrize(
    "repeat, until, weekdays, message",
    [
        ("daily", None, [], "needs an end date"),
        ("daily", date(2027, 1, 1), [], "before the start"),
        ("daily", date(2028, 6, 1), [], "within a year"),
        ("weekly", date(2027, 2, 1), [], "at least one day"),
        ("hourly", date(2027, 2, 1), [], "repeat must be one of"),
    ],
)
def test_invalid_series(repeat, until, weekdays, message):
    with pytest.raises(ValueError, match=message):
        occurrence_dates(JAN_12, repeat, until, weekdays)


def test_next_due_on_time():
    assert next_due(JAN_12, "daily", [], completed_on=JAN_12) == date(2027, 1, 13)


def test_next_due_weekly_done_late_skips_missed_week():
    sunday = date(2027, 1, 17)
    done_tuesday = date(2027, 1, 19)
    assert next_due(sunday, "weekly", [SUN], completed_on=done_tuesday) == date(2027, 1, 24)


def test_next_due_done_early_keeps_schedule():
    friday = date(2027, 1, 15)
    assert next_due(friday, "weekly", [FRI], completed_on=date(2027, 1, 13)) == date(2027, 1, 22)


def test_next_due_weekdays_skips_weekend():
    assert next_due(date(2027, 1, 15), "weekdays", [], completed_on=date(2027, 1, 15)) == date(2027, 1, 18)


def test_next_due_monthly():
    assert next_due(date(2027, 1, 20), "monthly", [], completed_on=date(2027, 1, 20)) == date(2027, 2, 20)


def test_next_due_none_for_one_off():
    assert next_due(JAN_12, "none", [], completed_on=JAN_12) is None


def test_first_occurrence():
    assert first_occurrence(JAN_12, "weekly", [MON, WED]) == date(2027, 1, 13)
    assert first_occurrence(date(2027, 1, 16), "weekdays", []) == date(2027, 1, 18)
    assert first_occurrence(JAN_12, "weekly", [TUE]) == JAN_12
    assert first_occurrence(JAN_12, "monthly", []) == JAN_12


def test_catch_up_moves_missed_routine_to_next_day_on_or_after_today():
    assert catch_up(date(2027, 1, 11), "daily", [], JAN_12) == JAN_12
    assert catch_up(date(2027, 1, 11), "weekly", [MON, WED], JAN_12) == date(2027, 1, 13)
    assert catch_up(date(2027, 1, 4), "weekly", [MON], JAN_12) == date(2027, 1, 18)
    assert catch_up(date(2027, 1, 11), "none", [], JAN_12) == date(2027, 1, 11)
    assert catch_up(date(2027, 1, 20), "daily", [], JAN_12) == date(2027, 1, 20)
