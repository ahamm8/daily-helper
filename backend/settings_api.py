from fastapi import APIRouter, Depends

import settings_store
from auth import require_api_key
from schemas import SettingsIn

router = APIRouter(prefix="/settings", dependencies=[Depends(require_api_key)])


@router.get("", response_model=SettingsIn)
def get_settings():
    return settings_store.load_all()


@router.put("", response_model=SettingsIn)
def put_settings(body: SettingsIn):
    return settings_store.save(body.model_dump())
