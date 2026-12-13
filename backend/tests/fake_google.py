import copy
from datetime import date, datetime, timedelta

from clock import LOCAL_TZ
from gcal_convert import start_date_of
from google_client import GoogleError
from recurrence import occurrence_dates
from rrule import from_rrule


def with_offset(moment: dict) -> dict:
    if "dateTime" in moment and "+" not in moment["dateTime"][10:] and "-" not in moment["dateTime"][10:]:
        naive = datetime.fromisoformat(moment["dateTime"])
        return {"dateTime": naive.replace(tzinfo=LOCAL_TZ).isoformat()}
    return moment


def moved_to(moment: dict, day: date, all_day_end: bool = False) -> dict:
    if "date" in moment:
        return {"date": (day + timedelta(days=1 if all_day_end else 0)).isoformat()}
    clock_part = moment["dateTime"][10:]
    return {"dateTime": day.isoformat() + clock_part, **({"timeZone": moment["timeZone"]} if "timeZone" in moment else {})}


class FakeCalendar:
    """In-memory stand-in for GoogleCalendar that expands simple recurring events like Google does."""

    def __init__(self):
        self.events = {}
        self.overrides = {}
        self.counter = 0
        self.fail = False
        self.refresh_token = "fake"

    def check(self):
        if self.fail:
            raise GoogleError(500, "Google is down")

    def insert(self, body):
        self.check()
        self.counter += 1
        event_id = f"g{self.counter}"
        self.events[event_id] = {**copy.deepcopy(body), "id": event_id}
        return self.events[event_id]

    def get(self, event_id):
        self.check()
        return copy.deepcopy(self.events[event_id])

    def patch(self, event_id, body):
        self.check()
        if event_id in self.events:
            self.events[event_id].update(copy.deepcopy(body))
            return self.events[event_id]
        self.overrides[event_id] = {**self.overrides.get(event_id, {}), **copy.deepcopy(body)}
        return self.overrides[event_id]

    def delete(self, event_id):
        self.check()
        del self.events[event_id]

    def cancel_instance(self, instance_id):
        return self.patch(instance_id, {"status": "cancelled"})

    def expand(self, event_id, event):
        start = start_date_of(event)
        repeat, weekdays, until = from_rrule(event["recurrence"], start)
        until = until or start + timedelta(days=300)
        if repeat == "custom":
            rule = dict(p.split("=") for p in event["recurrence"][-1][len("RRULE:"):].split(";"))
            codes = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
            days = [codes.index(c) for c in rule["BYDAY"].split(",")]
            every = int(rule.get("INTERVAL", 1))
            dates = [d for d in occurrence_dates(start, "weekly", until, days) if ((d - start).days // 7) % every == 0]
        else:
            dates = occurrence_dates(start, repeat, until, weekdays)
        dates = sorted(set(dates) | {start})
        for day in dates:
            instance_id = f"{event_id}_{day:%Y%m%d}"
            instance = {k: v for k, v in copy.deepcopy(event).items() if k != "recurrence"}
            instance.update(id=instance_id, recurringEventId=event_id)
            instance["start"] = moved_to(event["start"], day)
            instance["end"] = moved_to(event["end"], day, all_day_end=True)
            instance.update(copy.deepcopy(self.overrides.get(instance_id, {})))
            if instance.get("status") != "cancelled":
                yield instance

    def list_instances(self, time_min, time_max):
        self.check()
        result = []
        for event_id, event in self.events.items():
            items = self.expand(event_id, event) if "recurrence" in event else [copy.deepcopy(event)]
            for item in items:
                item["start"], item["end"] = with_offset(item["start"]), with_offset(item["end"])
                result.append(item)
        return result

    def titles_by_date(self):
        return sorted((i["start"].get("date") or i["start"]["dateTime"][:10], i["summary"])
                      for i in self.list_instances("", ""))
