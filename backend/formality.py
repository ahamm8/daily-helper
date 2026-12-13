import re
from typing import Literal

Level = Literal["casual", "class", "dressy"]

DRESSY_WORDS = (
    "interview", "presentation", "career fair", "banquet", "formal", "wedding",
    "gala", "networking", "recital", "conference", "funeral",
)
CLASS_WORDS = ("class", "lecture", "lab", "seminar", "recitation", "exam", "discussion")
MIN_CLASSES = 2


def mentions(title: str, words) -> bool:
    return any(re.search(rf"\b{re.escape(word)}\b", title.lower()) for word in words)


def at_time(event: dict) -> str:
    if event["all_day"] or event["start_time"] is None:
        return ""
    t = event["start_time"]
    hour = t.hour % 12 or 12
    minutes = f":{t.minute:02d}" if t.minute else ""
    return f" at {hour}{minutes} {'AM' if t.hour < 12 else 'PM'}"


def is_class(event: dict) -> bool:
    return event.get("category", "").strip().lower() == "class" or mentions(event["title"], CLASS_WORDS)


def infer_level(events: list[dict]) -> tuple[Level, str]:
    for event in events:
        if mentions(event["title"], DRESSY_WORDS):
            return "dressy", f"{event['title']}{at_time(event)}"
    classes = sum(is_class(e) for e in events)
    if classes >= MIN_CLASSES:
        return "class", f"{classes} classes today"
    if classes == 1:
        return "casual", "Only 1 class today"
    return "casual", "No classes today"


def get_today_formality(manual_choice: Level | None, events: list[dict]) -> tuple[Level, str]:
    if manual_choice:
        return manual_choice, "Picked by you"
    return infer_level(events)
