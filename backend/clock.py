from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

LOCAL_TZ = ZoneInfo("America/New_York")


def to_local(moment: datetime) -> datetime:
    return moment.astimezone(LOCAL_TZ)


def now() -> datetime:
    return to_local(datetime.now(timezone.utc)).replace(tzinfo=None)


def today() -> date:
    return now().date()
