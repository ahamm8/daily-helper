from datetime import date

import pytest

from rrule import from_rrule, to_rrule, with_until

MAY_4 = date(2027, 5, 4)
JAN_12 = date(2027, 1, 12)  # Tuesday


def test_no_repeat():
    assert to_rrule("none", [], None, all_day=False) is None


def test_weekly_timed_until_is_end_of_local_day_in_utc():
    assert to_rrule("weekly", [3, 1], MAY_4, all_day=False) == [
        "RRULE:FREQ=WEEKLY;BYDAY=TU,TH;UNTIL=20270505T035959Z"
    ]


def test_winter_until_uses_standard_time_offset():
    assert to_rrule("daily", [], date(2027, 1, 20), all_day=False) == [
        "RRULE:FREQ=DAILY;UNTIL=20270121T045959Z"
    ]


def test_all_day_until_is_plain_date():
    assert to_rrule("monthly", [], MAY_4, all_day=True) == ["RRULE:FREQ=MONTHLY;UNTIL=20270504"]


def test_weekdays():
    assert to_rrule("weekdays", [], MAY_4, all_day=True) == ["RRULE:FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR;UNTIL=20270504"]


@pytest.mark.parametrize(
    "repeat, weekdays, all_day",
    [("daily", [], False), ("weekdays", [], True), ("weekly", [1, 3], False), ("monthly", [], True)],
)
def test_round_trip(repeat, weekdays, all_day):
    rule = to_rrule(repeat, weekdays, MAY_4, all_day)
    assert from_rrule(rule, JAN_12) == (repeat, weekdays, MAY_4)


def test_weekly_without_byday_uses_start_weekday():
    assert from_rrule(["RRULE:FREQ=WEEKLY"], JAN_12) == ("weekly", [1], None)


def test_exdate_lines_are_ignored():
    rule = ["EXDATE;TZID=America/New_York:20270119T093000", "RRULE:FREQ=WEEKLY;BYDAY=TU;UNTIL=20270505T035959Z"]
    assert from_rrule(rule, JAN_12) == ("weekly", [1], MAY_4)


@pytest.mark.parametrize(
    "line",
    [
        "RRULE:FREQ=WEEKLY;INTERVAL=2;BYDAY=TU",
        "RRULE:FREQ=MONTHLY;BYDAY=2TU",
        "RRULE:FREQ=DAILY;COUNT=10",
        "RRULE:FREQ=YEARLY",
    ],
)
def test_rules_we_cannot_express_are_custom(line):
    assert from_rrule([line], JAN_12)[0] == "custom"


def test_custom_still_reports_until():
    assert from_rrule(["RRULE:FREQ=WEEKLY;INTERVAL=2;UNTIL=20270504"], JAN_12) == ("custom", [], MAY_4)


def test_with_until_replaces_end_and_drops_count():
    rule = ["EXDATE:20270119", "RRULE:FREQ=WEEKLY;INTERVAL=2;COUNT=10;BYDAY=TU"]
    assert with_until(rule, date(2027, 2, 1), all_day=True) == [
        "EXDATE:20270119", "RRULE:FREQ=WEEKLY;INTERVAL=2;BYDAY=TU;UNTIL=20270201"
    ]
