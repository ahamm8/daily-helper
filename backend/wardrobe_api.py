from fastapi import APIRouter, Depends, HTTPException

import clock
import db
import events_db
import gsync
import photo_store
import weather
from auth import require_api_key
from formality import Level, get_today_formality
from picker import LAUNDRY_TYPES, rank_outfits
from schemas import ItemIn, ItemOut, OutfitResponse, WeatherOut, WearRequest

router = APIRouter(dependencies=[Depends(require_api_key)])


@router.get("/items", response_model=list[ItemOut])
def list_items():
    return photo_store.with_links(db.list_items())


@router.post("/items", response_model=ItemOut, status_code=201)
def add_item(item: ItemIn):
    return photo_store.with_link(db.add_item(item.model_dump()))


@router.put("/items/{item_id}", response_model=ItemOut)
def update_item(item_id: int, item: ItemIn):
    updated = db.update_item(item_id, item.model_dump())
    if updated is None:
        raise HTTPException(404, "Item not found")
    return photo_store.with_link(updated)


@router.delete("/items/{item_id}", status_code=204)
def delete_item(item_id: int):
    item = db.get_item(item_id)
    if item is None or not db.delete_item(item_id):
        raise HTTPException(404, "Item not found")
    photo_store.remove_quietly(item.photo_path)


def today_weather():
    try:
        return weather.get_today()
    except weather.WeatherUnavailable as e:
        raise HTTPException(502, f"Weather service unavailable ({e})")


@router.get("/weather", response_model=WeatherOut)
def get_weather():
    return today_weather()


@router.get("/outfit", response_model=OutfitResponse)
def get_outfit(formality: Level | None = None, rank: int = 0):
    gsync.sync_if_due()
    today = clock.today()
    level, reason = get_today_formality(formality, events_db.list_events(today, today))
    w = today_weather()
    items = db.list_items()
    result = rank_outfits(items, w, level, today)
    total = len(result.outfits)
    rank = rank % total if total else 0
    best = result.outfits[rank] if total else None
    picks = best.picks if best else []
    linked = photo_store.with_links([p.item for p in picks])
    return {
        "weather": w,
        "formality": level,
        "formality_reason": reason,
        "rank": rank,
        "total": total,
        "score": best.score if best else None,
        "picks": [{"item": item, "reason": p.reason} for item, p in zip(linked, picks)],
        "notes": result.notes,
        "worn_today": photo_store.with_links([i for i in items if i.last_worn == today]),
    }


@router.post("/outfit/wear")
def wear_outfit(request: WearRequest):
    return {"updated": db.mark_worn(request.item_ids, clock.today(), LAUNDRY_TYPES)}


@router.post("/laundry")
def laundry_done():
    return {"cleaned": db.do_laundry()}
