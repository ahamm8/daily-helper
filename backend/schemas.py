import datetime as dt
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from picker import COLORS
from recurrence import check_series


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
    photo_url: str | None = None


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
    formality_reason: str
    rank: int
    total: int
    score: float | None
    picks: list[PickOut]
    notes: list[str]
    worn_today: list[ItemOut]


Repeat = Literal["none", "daily", "weekdays", "weekly", "monthly"]
EventRepeat = Literal["none", "daily", "weekdays", "weekly", "monthly", "custom"]
Scope = Literal["this", "following", "all"]


class EventIn(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    date: dt.date
    all_day: bool = False
    start_time: dt.time | None = None
    end_time: dt.time | None = None
    category: str = Field(default="", max_length=30)
    notes: str = ""
    repeat: EventRepeat = "none"
    weekdays: list[int] = []
    until: dt.date | None = None
    task_id: int | None = None

    @model_validator(mode="after")
    def check_times_and_repeat(self):
        if self.all_day:
            self.start_time = self.end_time = None
        elif self.start_time is None or self.end_time is None:
            raise ValueError("a timed event needs a start and end time")
        elif self.end_time <= self.start_time:
            raise ValueError("end time must be after start time")
        if any(d not in range(7) for d in self.weekdays):
            raise ValueError("weekdays must be 0 (Mon) to 6 (Sun)")
        if self.repeat not in ("weekly", "custom"):
            self.weekdays = []
        if self.repeat == "none":
            self.until = None
        if self.repeat == "weekly" and not self.weekdays:
            raise ValueError("pick at least one day of the week")
        if self.until is not None and self.until < self.date:
            raise ValueError("end date is before the start date")
        return self

    def check_new_series(self):
        if self.repeat == "custom":
            raise ValueError("custom repeat patterns can only be set in Google Calendar")
        check_series(self.date, self.repeat, self.until, self.weekdays)


class EventOut(BaseModel):
    id: int
    series_id: int | None
    date: dt.date
    all_day: bool
    start_time: dt.time | None
    end_time: dt.time | None
    title: str
    category: str
    notes: str
    repeat: EventRepeat
    weekdays: list[int]
    until: dt.date | None
    task_id: int | None


END_OF_DAY = dt.time(23, 59)


class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    due_date: dt.date | None = None
    due_time: dt.time | None = None
    duration_min: int = Field(default=30, ge=5, le=12 * 60)
    priority: int = Field(default=2, ge=1, le=3)
    category: str = Field(default="", max_length=30)
    notes: str = ""
    repeat: Repeat = "none"
    weekdays: list[int] = []

    @model_validator(mode="after")
    def check_due_and_repeat(self):
        if self.due_date is None:
            self.due_time = None
        elif self.due_time is None:
            self.due_time = END_OF_DAY
        if self.repeat != "none" and self.due_date is None:
            raise ValueError("a repeating task needs a due date")
        if any(d not in range(7) for d in self.weekdays):
            raise ValueError("weekdays must be 0 (Mon) to 6 (Sun)")
        if self.repeat == "weekly" and not self.weekdays:
            raise ValueError("pick at least one day of the week")
        if self.repeat != "weekly":
            self.weekdays = []
        return self


class TaskOut(TaskIn):
    id: int
    done: bool
    done_at: dt.datetime | None


class DayTask(TaskOut):
    overdue: bool
    preview: bool = False




class SettingsIn(BaseModel):
    work_start: dt.time
    work_end: dt.time
    buffer_min: int = Field(ge=0, le=60)
    notify_on: bool = True
    notify_mon_thu: dt.time = dt.time(6, 0)
    notify_fri_sun: dt.time = dt.time(9, 0)

    @model_validator(mode="after")
    def check_hours(self):
        if self.work_end <= self.work_start:
            raise ValueError("working hours must end after they start")
        return self


class PlanBlockOut(BaseModel):
    task_id: int
    title: str
    start: dt.datetime
    end: dt.datetime
    part: int
    parts: int


class UnplannedOut(BaseModel):
    task_id: int
    title: str
    minutes: int
    reason: str


class PlanOut(BaseModel):
    blocks: list[PlanBlockOut]
    unplanned: list[UnplannedOut]


class DayOut(BaseModel):
    date: dt.date
    all_day: list[EventOut]
    timed: list[EventOut]
    tasks: list[DayTask]
    plan: PlanOut | None


class BriefOut(BaseModel):
    date: dt.date
    send_at: dt.datetime
    title: str
    body: str


class BriefsOut(BaseModel):
    enabled: bool
    briefs: list[BriefOut]


class WeekDayOut(BaseModel):
    date: dt.date
    past: bool
    all_day: list[EventOut]
    timed: list[EventOut]
    tasks: list[DayTask]
    task_min: int
    free_min: int | None


class WeekOut(BaseModel):
    start: dt.date
    days: list[WeekDayOut]
