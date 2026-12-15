"""TikTok: Content Posting API (Direct Post, FILE_UPLOAD) + Display API für Zahlen.

Secrets: TT_CLIENT_KEY, TT_CLIENT_SECRET, TT_REFRESH_TOKEN (scripts/auth_tiktok.py)
Scopes: user.info.basic, user.info.stats, video.publish, video.upload, video.list
"""
from __future__ import annotations

import math
import time

import requests

from common import caption, config, fetch_video, env, update_secret

API = "https://open.tiktokapis.com/v2"
MB = 1024 * 1024
_token_cache: dict[str, str] = {}


def _access_token() -> str:
    if "access" in _token_cache:
        return _token_cache["access"]
    r = requests.post(
        f"{API}/oauth/token/",
        data={
            "client_key": env("TT_CLIENT_KEY"),
            "client_secret": env("TT_CLIENT_SECRET"),
            "grant_type": "refresh_token",
            "refresh_token": env("TT_REFRESH_TOKEN"),
        },
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        timeout=30,
    )
    r.raise_for_status()
    data = r.json()
    if "access_token" not in data:
        raise RuntimeError(f"TikTok-Token-Fehler: {data}")
    new_refresh = data.get("refresh_token")
    if new_refresh and new_refresh != env("TT_REFRESH_TOKEN"):
        update_secret("TT_REFRESH_TOKEN", new_refresh)
    _token_cache["access"] = data["access_token"]
    return data["access_token"]


def _call(path: str, json_body: dict | None = None, params: dict | None = None, method: str = "POST") -> dict:
    r = requests.request(
        method,
        f"{API}{path}",
        params=params,
        json=json_body,
        headers={
            "Authorization": f"Bearer {_access_token()}",
            "Content-Type": "application/json; charset=UTF-8",
        },
        timeout=60,
    )
    data = r.json()
    err = data.get("error", {})
    if r.status_code >= 400 or (err.get("code") not in (None, "ok")):
        raise RuntimeError(f"TikTok {path}: {r.status_code} {err}")
    return data.get("data", {})


def _chunking(size: int) -> tuple[int, int]:
    if size <= 64 * MB:
        return size, 1
    chunk = 10 * MB
    return chunk, math.floor(size / chunk)  # letzter Chunk nimmt den Rest auf


def post(item: dict, due=None) -> dict:
    cfg = config()["platforms"]["tiktok"]
    if cfg.get("mode") == "buffer":
        import buffer
        return buffer.post(item, due)
    draft = cfg.get("mode", "draft") == "draft"
    privacy = None
    if not draft:
        wanted = cfg.get("privacy", "SELF_ONLY")
        creator = _call("/post/publish/creator_info/query/")
        options = creator.get("privacy_level_options", [])
        privacy = wanted if wanted in options else "SELF_ONLY"

    path = fetch_video(item)
    try:
        size = path.stat().st_size
        chunk, count = _chunking(size)
        source = {
            "source": "FILE_UPLOAD",
            "video_size": size,
            "chunk_size": chunk,
            "total_chunk_count": count,
        }
        if draft:
            # Entwurf landet in der TikTok-App (Posteingang) – du tippst dort auf "Posten".
            init = _call("/post/publish/inbox/video/init/", {"source_info": source})
        else:
            init = _call("/post/publish/video/init/", {
                "post_info": {
                    "title": caption(item, 2200),
                    "privacy_level": privacy,
                    "disable_duet": False,
                    "disable_comment": False,
                    "disable_stitch": False,
                },
                "source_info": source,
            })
        publish_id, upload_url = init["publish_id"], init["upload_url"]
        with path.open("rb") as f:
            for i in range(count):
                start = i * chunk
                end = size - 1 if i == count - 1 else start + chunk - 1
                f.seek(start)
                part = f.read(end - start + 1)
                requests.put(upload_url, data=part, timeout=300, headers={
                    "Content-Type": "video/mp4",
                    "Content-Length": str(len(part)),
                    "Content-Range": f"bytes {start}-{end}/{size}",
                }).raise_for_status()
    finally:
        path.unlink(missing_ok=True)

    # Auf Verarbeitung warten (max. ~10 Min.)
    status = {}
    for _ in range(60):
        status = _call("/post/publish/status/fetch/", {"publish_id": publish_id})
        if status.get("status") in ("PUBLISH_COMPLETE", "SEND_TO_USER_INBOX", "FAILED"):
            break
        time.sleep(10)
    if status.get("status") == "FAILED":
        raise RuntimeError(f"TikTok-Upload fehlgeschlagen: {status.get('fail_reason')}")
    if draft and status.get("status") != "SEND_TO_USER_INBOX":
        # Nicht als Erfolg zählen, wenn der Entwurf nicht wirklich im TikTok-Posteingang liegt.
        raise RuntimeError(f"TikTok-Entwurf nicht zugestellt (Status: {status.get('status')})")
    # Feldname ist in der TikTok-API tatsächlich so geschrieben.
    ids = status.get("publicaly_available_post_id") or []
    remote_id = str(ids[0]) if ids else None
    if draft:
        return {"remote_id": None, "publish_id": publish_id, "draft": True,
                "url": None, "note": "Entwurf in der TikTok-App – dort Caption einfügen und posten"}
    return {
        "remote_id": remote_id,
        "publish_id": publish_id,
        "privacy": privacy,
        "url": f"https://www.tiktok.com/video/{remote_id}" if remote_id else None,
    }


def video_stats(remote_ids: list[str]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    ids = [i for i in remote_ids if i]
    for i in range(0, len(ids), 20):
        data = _call(
            "/video/query/",
            {"filters": {"video_ids": ids[i:i + 20]}},
            params={"fields": "id,view_count,like_count,comment_count,share_count"},
        )
        for v in data.get("videos", []):
            out[str(v["id"])] = {
                "views": v.get("view_count", 0),
                "likes": v.get("like_count", 0),
                "comments": v.get("comment_count", 0),
                "shares": v.get("share_count", 0),
            }
    return out


def recent_videos(max_count: int = 20) -> list[dict]:
    """Die neuesten eigenen Videos (id, Beschreibung, Erstellzeit)."""
    data = _call("/video/list/", {"max_count": max_count},
                 params={"fields": "id,title,video_description,create_time"})
    return data.get("videos", [])


def followers() -> int | None:
    data = _call("/user/info/", params={"fields": "follower_count"}, method="GET")
    return data.get("user", {}).get("follower_count")
