from datetime import date, datetime, time, timezone

from clock import LOCAL_TZ

DAY_CODES = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
WEEKDAYS = [0, 1, 2, 3, 4]
SUPPORTED_KEYS = {"FREQ", "UNTIL", "BYDAY", "WKST"}


def format_until(until: date, all_day: bool) -> str:
    if all_day:
        return until.strftime("%Y%m%d")
    end_of_day = datetime.combine(until, time(23, 59, 59), tzinfo=LOCAL_TZ)
    return end_of_day.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def parse_until(value: str) -> date:
    if "T" not in value:
        return datetime.strptime(value, "%Y%m%d").date()
    moment = datetime.strptime(value.rstrip("Z"), "%Y%m%dT%H%M%S")
    if value.endswith("Z"):
        moment = moment.replace(tzinfo=timezone.utc).astimezone(LOCAL_TZ)
    return moment.date()


def to_rrule(repeat: str, weekdays: list[int], until: date | None, all_day: bool) -> list[str] | None:
    if repeat == "none":
        return None
    parts = {
        "daily": ["FREQ=DAILY"],
        "weekdays": ["FREQ=WEEKLY", "BYDAY=" + ",".join(DAY_CODES[d] for d in WEEKDAYS)],
        "weekly": ["FREQ=WEEKLY", "BYDAY=" + ",".join(DAY_CODES[d] for d in sorted(weekdays))],
        "monthly": ["FREQ=MONTHLY"],
    }[repeat]
    if until is not None:
        parts.append("UNTIL=" + format_until(until, all_day))
    return ["RRULE:" + ";".join(parts)]


def from_rrule(recurrence: list[str], start: date) -> tuple[str, list[int], date | None]:
    rules = [line[len("RRULE:"):] for line in recurrence if line.startswith("RRULE:")]
    if len(rules) != 1:
        return "custom", [], None
    params = dict(part.split("=", 1) for part in rules[0].split(";"))
    until = parse_until(params["UNTIL"]) if "UNTIL" in params else None
    if set(params) - SUPPORTED_KEYS:
        return "custom", [], until

    freq, byday = params["FREQ"], params.get("BYDAY")
    if freq == "DAILY" and byday is None:
        return "daily", [], until
    if freq == "MONTHLY" and byday is None:
        return "monthly", [], until
    if freq == "WEEKLY":
        if byday is None:
            return "weekly", [start.weekday()], until
        codes = byday.split(",")
        if not all(code in DAY_CODES for code in codes):
            return "custom", [], until
        days = sorted(DAY_CODES.index(code) for code in codes)
        if days == WEEKDAYS:
            return "weekdays", [], until
        return "weekly", days, until
    return "custom", [], until


def with_until(recurrence: list[str], until: date, all_day: bool) -> list[str]:
    result = []
    for line in recurrence:
        if line.startswith("RRULE:"):
            parts = [p for p in line[len("RRULE:"):].split(";") if not p.startswith(("UNTIL=", "COUNT="))]
            line = "RRULE:" + ";".join(parts + ["UNTIL=" + format_until(until, all_day)])
        result.append(line)
    return result
