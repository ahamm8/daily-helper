from contextlib import asynccontextmanager
from datetime import date

import httpx
from fastapi import FastAPI, HTTPException

import db
import weather
from formality import Level, get_today_formality
from picker import LAUNDRY_TYPES, rank_outfits
from schemas import ItemIn, ItemOut, OutfitResponse, WeatherOut, WearRequest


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


def today_weather():
    try:
        return weather.get_today()
    except httpx.HTTPError:
        raise HTTPException(502, "Weather service unavailable")


@app.get("/weather", response_model=WeatherOut)
def get_weather():
    return today_weather()


@app.get("/outfit", response_model=OutfitResponse)
def get_outfit(formality: Level | None = None, rank: int = 0):
    level = get_today_formality(formality)
    w = today_weather()
    result = rank_outfits(db.list_items(), w, level, date.today())
    total = len(result.outfits)
    rank = rank % total if total else 0
    best = result.outfits[rank] if total else None
    return {
        "weather": w,
        "formality": level,
        "rank": rank,
        "total": total,
        "score": best.score if best else None,
        "picks": best.picks if best else [],
        "notes": result.notes,
    }


@app.post("/outfit/wear")
def wear_outfit(request: WearRequest):
    updated = db.mark_worn(request.item_ids, date.today(), LAUNDRY_TYPES)
    return {"updated": updated}


@app.post("/laundry")
def laundry_done():
    return {"cleaned": db.do_laundry()}
