import os
from dataclasses import asdict

import httpx

from picker import Item

BUCKET = "clothing-photos"
LINK_SECONDS = 60 * 60
MAX_BYTES = 5 * 1024 * 1024
TYPES = {"image/jpeg": "jpg", "image/png": "png"}


class PhotoStorage:
    def __init__(self, base_url: str, secret_key: str):
        self.base = base_url.rstrip("/") + "/storage/v1"
        self.headers = {"apikey": secret_key}

    def upload(self, path: str, data: bytes, content_type: str) -> None:
        response = httpx.post(f"{self.base}/object/{BUCKET}/{path}", content=data, timeout=30,
                              headers={**self.headers, "Content-Type": content_type})
        response.raise_for_status()

    def delete(self, paths: list[str]) -> None:
        response = httpx.request("DELETE", f"{self.base}/object/{BUCKET}", json={"prefixes": paths},
                                 headers=self.headers, timeout=30)
        response.raise_for_status()

    def links(self, paths: list[str]) -> dict[str, str]:
        response = httpx.post(f"{self.base}/object/sign/{BUCKET}", json={"expiresIn": LINK_SECONDS, "paths": paths},
                              headers=self.headers, timeout=30)
        response.raise_for_status()
        return {row["path"]: self.base + row["signedURL"] for row in response.json() if row.get("signedURL")}


def storage() -> PhotoStorage | None:
    url, key = os.environ.get("SUPABASE_URL"), os.environ.get("SUPABASE_SECRET_KEY")
    return PhotoStorage(url, key) if url and key else None


def with_links(items: list[Item]) -> list[dict]:
    paths = [i.photo_path for i in items if i.photo_path]
    links = {}
    store = storage()
    if paths and store:
        try:
            links = store.links(paths)
        except httpx.HTTPError as e:
            print(f"Photo links failed: {e}", flush=True)
    return [{**asdict(i), "photo_url": links.get(i.photo_path)} for i in items]


def with_link(item: Item) -> dict:
    return with_links([item])[0]


def remove_quietly(path: str | None) -> None:
    store = storage()
    if path and store:
        try:
            store.delete([path])
        except httpx.HTTPError as e:
            print(f"Photo delete failed: {e}", flush=True)
