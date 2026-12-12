from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from picker import COLORS


class ItemIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    type: Literal["top", "bottom", "outerwear", "shoes"]
    color: str
    warmth: int = Field(ge=1, le=5)
    formality: int = Field(ge=1, le=5)
    rain_ok: bool = False
    last_worn: date | None = None
    clean: bool = True

    @field_validator("color")
    @classmethod
    def color_in_palette(cls, value: str) -> str:
        value = value.strip().lower()
        if value not in COLORS:
            raise ValueError(f"color must be one of {sorted(COLORS)}")
        return value


class ItemOut(ItemIn):
    id: int


class WearRequest(BaseModel):
    item_ids: list[int] = Field(min_length=1)


class WeatherOut(BaseModel):
    high_f: float
    low_f: float
    precip_pct: int


class PickOut(BaseModel):
    item: ItemOut
    reason: str


class OutfitResponse(BaseModel):
    weather: WeatherOut
    formality: str
    rank: int
    total: int
    score: float | None
    picks: list[PickOut]
    notes: list[str]
