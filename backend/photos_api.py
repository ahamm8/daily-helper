from uuid import uuid4

import httpx
from fastapi import APIRouter, Depends, HTTPException, UploadFile

import db
import photo_store
from auth import require_api_key
from schemas import ItemOut

router = APIRouter(prefix="/items/{item_id}/photo", dependencies=[Depends(require_api_key)])


def item_or_404(item_id: int):
    item = db.get_item(item_id)
    if item is None:
        raise HTTPException(404, "Item not found")
    return item


@router.post("", response_model=ItemOut)
async def upload_photo(item_id: int, file: UploadFile):
    store = photo_store.storage()
    if store is None:
        raise HTTPException(503, "Photo storage isn't set up on the server yet.")
    item = item_or_404(item_id)
    extension = photo_store.TYPES.get(file.content_type)
    if extension is None:
        raise HTTPException(415, "Photos must be JPEG or PNG.")
    data = await file.read()
    if len(data) > photo_store.MAX_BYTES:
        raise HTTPException(413, "Photo is too large (max 5 MB).")
    path = f"items/{item_id}-{uuid4().hex}.{extension}"
    try:
        store.upload(path, data, file.content_type)
    except httpx.HTTPError:
        raise HTTPException(502, "Couldn't save the photo. Try again.")
    db.set_photo(item_id, path)
    photo_store.remove_quietly(item.photo_path)
    return photo_store.with_link(db.get_item(item_id))


@router.delete("", status_code=204)
def delete_photo(item_id: int):
    item = item_or_404(item_id)
    db.set_photo(item_id, None)
    photo_store.remove_quietly(item.photo_path)
