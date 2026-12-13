from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

Gap = tuple[datetime, datetime]


@dataclass
class Settings:
    work_start: time = time(8, 0)
    work_end: time = time(22, 0)
    buffer_min: int = 10
    min_chunk_min: int = 30
    ahead_days: int = 7


@dataclass
class PlanTask:
    id: int
    title: str
    priority: int
    remaining_min: int
    due: datetime | None


@dataclass
class Block:
    task_id: int
    title: str
    start: datetime
    end: datetime
    part: int = 1
    parts: int = 1


@dataclass
class Unplanned:
    task_id: int
    title: str
    minutes: int
    reason: str


@dataclass
class DayPlan:
    day: date
    blocks: list[Block] = field(default_factory=list)
    unplanned: list[Unplanned] = field(default_factory=list)


def minutes(start: datetime, end: datetime) -> int:
    return int((end - start).total_seconds() // 60)


def round_up(moment: datetime, step: int = 15) -> datetime:
    moment = moment.replace(second=0, microsecond=0)
    extra = (-moment.minute) % step
    return moment + timedelta(minutes=extra)


def format_clock(moment: datetime) -> str:
    hour = moment.hour % 12 or 12
    mins = f":{moment.minute:02d}" if moment.minute else ""
    return f"{hour}{mins} {'AM' if moment.hour < 12 else 'PM'}"


def free_gaps(day: date, busy: list[Gap], settings: Settings, now: datetime) -> list[Gap]:
    start = datetime.combine(day, settings.work_start)
    end = datetime.combine(day, settings.work_end)
    if day == now.date():
        start = max(start, round_up(now))
    if start >= end:
        return []
    pad = timedelta(minutes=settings.buffer_min)
    gaps, cursor = [], start
    for busy_start, busy_end in sorted(busy):
        busy_start, busy_end = busy_start - pad, busy_end + pad
        if busy_end <= cursor:
            continue
        if busy_start >= end:
            break
        if busy_start > cursor:
            gaps.append((cursor, busy_start))
        cursor = max(cursor, busy_end)
    if cursor < end:
        gaps.append((cursor, end))
    return gaps


def usable(gaps: list[Gap], deadline: datetime | None) -> list[int]:
    return [i for i, (s, e) in enumerate(gaps) if deadline is None or s < deadline]


def clip(gap: Gap, deadline: datetime | None) -> Gap:
    start, end = gap
    return (start, min(end, deadline)) if deadline else gap


def place(task: PlanTask, gaps: list[Gap], settings: Settings, now: datetime) -> list[tuple[datetime, datetime]]:
    deadline = task.due if task.due is not None and task.due > now else None
    candidates = usable(gaps, deadline)
    for i in candidates:
        start, end = clip(gaps[i], deadline)
        if minutes(start, end) >= task.remaining_min:
            block_end = start + timedelta(minutes=task.remaining_min)
            gaps[i] = (block_end, gaps[i][1])
            return [(start, block_end)]

    pieces, left = [], task.remaining_min
    for i in candidates:
        start, end = clip(gaps[i], deadline)
        take = min(minutes(start, end), left)
        if 0 < left - take < settings.min_chunk_min:
            take = left - settings.min_chunk_min
        if take < settings.min_chunk_min:
            continue
        block_end = start + timedelta(minutes=take)
        pieces.append((start, block_end))
        gaps[i] = (block_end, gaps[i][1])
        left -= take
        if left == 0:
            break
    return pieces


def must_do_key(task: PlanTask, now: datetime):
    overdue = task.due is not None and task.due < now
    return (not overdue, task.due or datetime.max, -task.priority, task.remaining_min, task.id)


def plan_day(day: date, busy: list[Gap], tasks: list[PlanTask], settings: Settings, now: datetime) -> DayPlan:
    plan = DayPlan(day)
    gaps = free_gaps(day, busy, settings, now)
    horizon = day + timedelta(days=settings.ahead_days)
    must = [t for t in tasks if t.remaining_min > 0 and (t.due is None or t.due.date() <= day)]
    ahead = [t for t in tasks if t.remaining_min > 0 and t.due is not None and day < t.due.date() <= horizon]

    def schedule(task: PlanTask):
        pieces = place(task, gaps, settings, now)
        for n, (start, end) in enumerate(pieces, 1):
            plan.blocks.append(Block(task.id, task.title, start, end, n, len(pieces)))
        task.remaining_min -= sum(minutes(s, e) for s, e in pieces)

    for task in sorted(must, key=lambda t: must_do_key(t, now)):
        schedule(task)
        if task.remaining_min > 0:
            due_today = task.due is not None and task.due.date() == day and task.due >= now
            reason = f"not enough free time before {format_clock(task.due)}" if due_today else "not enough free time today"
            plan.unplanned.append(Unplanned(task.id, task.title, task.remaining_min, reason))

    for task in sorted(ahead, key=lambda t: (t.due, -t.priority, t.id)):
        schedule(task)

    plan.blocks.sort(key=lambda b: b.start)
    return plan


def plan_days(days: list[date], busy_by_day: dict[date, list[Gap]], tasks: list[PlanTask],
              settings: Settings, now: datetime) -> list[DayPlan]:
    return [plan_day(day, busy_by_day.get(day, []), tasks, settings, now) for day in days]
