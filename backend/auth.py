import os
import secrets

from fastapi import Header, HTTPException


def require_api_key(x_api_key: str = Header(default="")):
    expected = os.environ.get("API_KEY")
    if expected and not secrets.compare_digest(x_api_key, expected):
        raise HTTPException(401, "Missing or wrong API key")
