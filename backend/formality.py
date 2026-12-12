from typing import Literal

Level = Literal["casual", "class", "dressy"]
DEFAULT_LEVEL: Level = "class"


def get_today_formality(manual_choice: Level | None = None) -> Level:
    return manual_choice or DEFAULT_LEVEL
