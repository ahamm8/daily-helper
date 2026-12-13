import re
from typing import Literal

Level = Literal["casual", "class", "dressy"]

DRESSY_WORDS = (
    "interview", "presentation", "career fair", "banquet", "formal", "wedding",
    "gala", "networking", "recital", "conference", "funeral",
)


def mentions(title: str, words) -> bool:
    return any(re.search(rf"\b{re.escape(word)}\b", title.lower()) for word in words)


def at_time(event: dict) -> str:
    if event["all_day"] or event["start_time"] is None:
        return ""
    t = event["start_time"]
    hour = t.hour % 12 or 12
    minutes = f":{t.minute:02d}" if t.minute else ""
    return f" at {hour}{minutes} {'AM' if t.hour < 12 else 'PM'}"


def infer_level(events: list[dict]) -> tuple[Level, str]:
    for event in events:
        if mentions(event["title"], DRESSY_WORDS):
            return "dressy", f"{event['title']}{at_time(event)}"
    if events:
        count = len(events)
        return "class", f"{count} event{'s' if count != 1 else ''} on your calendar today"
    return "casual", "Nothing on your calendar today"


def get_today_formality(manual_choice: Level | None, events: list[dict]) -> tuple[Level, str]:
    if manual_choice:
        return manual_choice, "Picked by you"
    return infer_level(events)
