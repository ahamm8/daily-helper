from contextlib import asynccontextmanager

from fastapi import FastAPI

import agenda_api
import db
import events_api
import google_api
import photos_api
import plan_api
import settings_api
import tasks_api
import wardrobe_api


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="Daily Helper", lifespan=lifespan)


@app.get("/")
def health_check():
    db.ping()
    return {"status": "ok"}


for router in (
    wardrobe_api.router,
    photos_api.router,
    agenda_api.router,
    events_api.router,
    tasks_api.router,
    plan_api.router,
    settings_api.router,
    google_api.protected,
    google_api.public,
):
    app.include_router(router)
