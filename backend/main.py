from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException

import db
from schemas import ItemIn, ItemOut


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="Daily Helper", lifespan=lifespan)


@app.get("/")
def health_check():
    return {"status": "ok"}


@app.get("/items", response_model=list[ItemOut])
def list_items():
    return db.list_items()


@app.post("/items", response_model=ItemOut, status_code=201)
def add_item(item: ItemIn):
    return db.add_item(item.model_dump())


@app.put("/items/{item_id}", response_model=ItemOut)
def update_item(item_id: int, item: ItemIn):
    updated = db.update_item(item_id, item.model_dump())
    if updated is None:
        raise HTTPException(404, "Item not found")
    return updated


@app.delete("/items/{item_id}", status_code=204)
def delete_item(item_id: int):
    if not db.delete_item(item_id):
        raise HTTPException(404, "Item not found")
