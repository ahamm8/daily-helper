from fastapi import APIRouter, Depends, HTTPException

import clock
import tasks_db
from auth import require_api_key
from schemas import TaskIn, TaskOut

router = APIRouter(prefix="/tasks", dependencies=[Depends(require_api_key)])


def found(task):
    if task is None:
        raise HTTPException(404, "Task not found")
    return task


@router.get("", response_model=list[TaskOut])
def list_tasks(include_done: bool = False):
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


@router.post("/{task_id}/complete", response_model=TaskOut)
def complete_task(task_id: int):
    return found(tasks_db.complete_task(task_id, clock.now()))


@router.post("/{task_id}/reopen", response_model=TaskOut)
def reopen_task(task_id: int):
    return found(tasks_db.reopen_task(task_id))
