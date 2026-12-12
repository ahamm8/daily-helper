import os
import secrets
from contextlib import asynccontextmanager
from datetime import date

import httpx
from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException

import db
import weather
from formality import Level, get_today_formality
from picker import LAUNDRY_TYPES, rank_outfits
from schemas import ItemIn, ItemOut, OutfitResponse, WeatherOut, WearRequest


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    yield


def require_api_key(x_api_key: str = Header(default="")):
    expected = os.environ.get("API_KEY")
    if expected and not secrets.compare_digest(x_api_key, expected):
        raise HTTPException(401, "Missing or wrong API key")


app = FastAPI(title="Daily Helper", lifespan=lifespan)
api = APIRouter(dependencies=[Depends(require_api_key)])


@app.get("/")
def health_check():
    db.ping()
    return {"status": "ok"}


@api.get("/items", response_model=list[ItemOut])
def list_items():
    return db.list_items()


@api.post("/items", response_model=ItemOut, status_code=201)
def add_item(item: ItemIn):
    return db.add_item(item.model_dump())


@api.put("/items/{item_id}", response_model=ItemOut)
def update_item(item_id: int, item: ItemIn):
    updated = db.update_item(item_id, item.model_dump())
    if updated is None:
        raise HTTPException(404, "Item not found")
    return updated


@api.delete("/items/{item_id}", status_code=204)
def delete_item(item_id: int):
    if not db.delete_item(item_id):
        raise HTTPException(404, "Item not found")


def today_weather():
    try:
        return weather.get_today()
    except httpx.HTTPError:
        raise HTTPException(502, "Weather service unavailable")


@api.get("/weather", response_model=WeatherOut)
def get_weather():
    return today_weather()


@api.get("/outfit", response_model=OutfitResponse)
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


@api.post("/outfit/wear")
def wear_outfit(request: WearRequest):
    updated = db.mark_worn(request.item_ids, date.today(), LAUNDRY_TYPES)
    return {"updated": updated}


@api.post("/laundry")
def laundry_done():
    return {"cleaned": db.do_laundry()}


app.include_router(api)
