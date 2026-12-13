from fastapi import APIRouter, Depends, HTTPException

import clock
import events_db
import gsync
import tasks_db
from auth import require_api_key
from events_api import google_failure
from google_client import GoogleAuthExpired, GoogleError
from schemas import TaskIn, TaskOut

router = APIRouter(prefix="/tasks", dependencies=[Depends(require_api_key)])


def found(task):
    if task is None:
        raise HTTPException(404, "Task not found")
    return task


@router.get("", response_model=list[TaskOut])
def list_tasks(include_done: bool = False):
    tasks_db.roll_missed_routines(clock.today())
    return tasks_db.list_tasks(include_done)


@router.post("", response_model=TaskOut, status_code=201)
def add_task(task: TaskIn):
    return tasks_db.add_task(task.model_dump())


@router.put("/{task_id}", response_model=TaskOut)
def update_task(task_id: int, task: TaskIn):
    return found(tasks_db.update_task(task_id, task.model_dump()))


@router.delete("/{task_id}", status_code=204)
def delete_task(task_id: int):
    if not tasks_db.delete_task(task_id):
        raise HTTPException(404, "Task not found")


def clear_upcoming_blocks(task_id: int, now) -> None:
    blocks = events_db.upcoming_task_blocks(task_id, now)
    cal = gsync.calendar()
    try:
        for block in blocks:
            if cal is None or block["google_id"] is None:
                events_db.delete_event(block["id"], "this")
            else:
                gsync.delete_event(cal, block, "this")
        if blocks and cal is not None:
            gsync.refresh_after_write(cal)
    except (GoogleError, GoogleAuthExpired) as e:
        raise google_failure(e)


@router.post("/{task_id}/complete", response_model=TaskOut)
def complete_task(task_id: int):
    now = clock.now()
    found(tasks_db.get_task(task_id))
    clear_upcoming_blocks(task_id, now)
    return tasks_db.complete_task(task_id, now)


@router.post("/{task_id}/reopen", response_model=TaskOut)
def reopen_task(task_id: int):
    return found(tasks_db.reopen_task(task_id))
