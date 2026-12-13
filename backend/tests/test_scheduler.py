from datetime import date, datetime, time, timedelta

from scheduler import PlanTask, Settings, free_gaps, plan_day, plan_days, round_up

DAY = date(2027, 1, 12)
NEXT = DAY + timedelta(days=1)
MORNING = datetime(2027, 1, 12, 7, 0)
S = Settings()


def at(h, m=0, day=DAY):
    return datetime.combine(day, time(h, m))


def task(id, mins, due=None, priority=2, title=None):
    return PlanTask(id, title or f"T{id}", priority, mins, due)


def spans(plan):
    return [(b.task_id, b.start.strftime("%H:%M"), b.end.strftime("%H:%M")) for b in plan.blocks]


def test_round_up_to_quarter_hour():
    assert round_up(datetime(2027, 1, 12, 9, 1)) == at(9, 15)
    assert round_up(datetime(2027, 1, 12, 9, 15)) == at(9, 15)


def test_free_gaps_with_buffer_and_merged_events():
    busy = [(at(9, 30), at(10, 45)), (at(10, 50), at(11, 30)), (at(14), at(15))]
    assert free_gaps(DAY, busy, S, MORNING) == [
        (at(8), at(9, 20)), (at(11, 40), at(13, 50)), (at(15, 10), at(22)),
    ]


def test_today_starts_from_now():
    assert free_gaps(DAY, [], S, datetime(2027, 1, 12, 13, 7)) == [(at(13, 15), at(22))]
    assert free_gaps(DAY, [], S, datetime(2027, 1, 12, 23, 0)) == []


def test_custom_hours_and_buffer():
    settings = Settings(work_start=time(10), work_end=time(12), buffer_min=0)
    assert free_gaps(DAY, [(at(11), at(11, 30))], settings, MORNING) == [(at(10), at(11)), (at(11, 30), at(12))]


def test_whole_task_goes_in_earliest_gap_that_fits():
    busy = [(at(8, 30), at(17))]
    plan = plan_day(DAY, busy, [task(1, 60)], S, MORNING)
    assert spans(plan) == [(1, "17:10", "18:10")]


def test_tasks_fill_gap_back_to_back():
    plan = plan_day(DAY, [], [task(1, 60), task(2, 30)], S, MORNING)
    assert spans(plan) == [(2, "08:00", "08:30"), (1, "08:30", "09:30")]


def test_order_overdue_then_due_then_priority():
    now = datetime(2027, 1, 12, 7, 0)
    tasks = [
        task(1, 30, priority=3),
        task(2, 30, due=at(18)),
        task(3, 30, due=at(23, 59, DAY - timedelta(days=1))),
        task(4, 30, due=at(18), priority=3),
    ]
    plan = plan_day(DAY, [], tasks, S, now)
    assert [b.task_id for b in plan.blocks] == [3, 4, 2, 1]


def test_long_task_splits_into_chunks():
    busy = [(at(9, 10), at(10)), (at(11, 10), at(22))]
    plan = plan_day(DAY, busy, [task(1, 110, title="Lab report")], S, MORNING)
    assert spans(plan) == [(1, "08:00", "09:00"), (1, "10:10", "11:00")]
    assert [(b.part, b.parts) for b in plan.blocks] == [(1, 2), (2, 2)]
    assert plan.unplanned == []


def test_split_avoids_tiny_leftover():
    busy = [(at(9, 10), at(10)), (at(11, 10), at(22))]
    plan = plan_day(DAY, busy, [task(1, 80)], S, MORNING)
    assert spans(plan) == [(1, "08:00", "08:50"), (1, "10:10", "10:40")]


def test_deadline_is_respected():
    busy = [(at(8), at(11))]
    plan = plan_day(DAY, busy, [task(1, 60, due=at(11, 30))], S, MORNING)
    assert plan.blocks == []
    assert [(u.minutes, u.reason) for u in plan.unplanned] == [(60, "not enough free time before 11:30 AM")]


def test_partial_placement_reports_remainder():
    busy = [(at(9, 10), at(22))]
    plan = plan_day(DAY, busy, [task(1, 120)], S, MORNING)
    assert spans(plan) == [(1, "08:00", "09:00")]
    assert [(u.minutes, u.reason) for u in plan.unplanned] == [(60, "not enough free time today")]


def test_short_task_never_split_below_chunk():
    busy = [(at(8, 10), at(8, 30)), (at(8, 50), at(22))]
    plan = plan_day(DAY, busy, [task(1, 45)], S, MORNING)
    assert plan.blocks == [] and plan.unplanned[0].minutes == 45


def test_work_ahead_uses_leftover_time_only():
    busy = [(at(9, 10), at(22))]
    tasks = [task(1, 30, due=at(23, 59, NEXT)), task(2, 60)]
    plan = plan_day(DAY, busy, tasks, S, MORNING)
    assert [b.task_id for b in plan.blocks] == [2]
    assert plan.unplanned == []


def test_work_ahead_respects_horizon():
    far = task(1, 30, due=at(23, 59, DAY + timedelta(days=8)))
    near = task(2, 30, due=at(23, 59, DAY + timedelta(days=7)))
    plan = plan_day(DAY, [], [far, near], S, MORNING)
    assert [b.task_id for b in plan.blocks] == [2]


def test_multi_day_carries_remaining_time():
    tasks = [task(1, 180, due=at(23, 59, NEXT))]
    busy = {DAY: [(at(9, 10), at(22))], NEXT: []}
    today, tomorrow = plan_days([DAY, NEXT], busy, tasks, S, MORNING)
    assert spans(today) == [(1, "08:00", "09:00")]
    assert spans(tomorrow) == [(1, "08:00", "10:00")]


def test_task_planned_today_not_repeated_tomorrow():
    today, tomorrow = plan_days([DAY, NEXT], {}, [task(1, 60)], S, MORNING)
    assert len(today.blocks) == 1 and tomorrow.blocks == []
