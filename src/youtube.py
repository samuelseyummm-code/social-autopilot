"""YouTube: Upload über die Data API v3, Zahlen über videos.list / channels.list.

Secrets: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN (scripts/auth_youtube.py)
"""
from __future__ import annotations

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

from common import caption, config, fetch_video, env

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]


def _client():
    creds = Credentials(
        None,
        refresh_token=env("YT_REFRESH_TOKEN"),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=env("YT_CLIENT_ID"),
        client_secret=env("YT_CLIENT_SECRET"),
        scopes=SCOPES,
    )
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def post(item: dict) -> dict:
    cfg = config()["platforms"]["youtube"]
    path = fetch_video(item)
    try:
        body = {
            "snippet": {
                "title": item["title"][:100],
                "description": (caption({**item, "title": ""}, 4980).rstrip() + "\n\n#Shorts"),  # senkrecht + unter 3 Min = Short
                "tags": [h.lstrip("#") for h in item.get("hashtags", [])],
                "categoryId": str(cfg.get("category_id", "22")),
            },
            "status": {
                "privacyStatus": cfg.get("privacy", "public"),
                "selfDeclaredMadeForKids": False,
            },
        }
        req = _client().videos().insert(
            part="snippet,status",
            body=body,
            media_body=MediaFileUpload(str(path), chunksize=-1, resumable=True, mimetype="video/mp4"),
        )
        resp = None
        while resp is None:
            _, resp = req.next_chunk()
    finally:
        path.unlink(missing_ok=True)
    vid = resp["id"]
    return {"remote_id": vid, "url": f"https://youtu.be/{vid}"}


def video_stats(remote_ids: list[str]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    yt = _client()
    for i in range(0, len(remote_ids), 50):
        resp = yt.videos().list(part="statistics", id=",".join(remote_ids[i:i + 50])).execute()
        for v in resp.get("items", []):
            s = v.get("statistics", {})
            out[v["id"]] = {
                "views": int(s.get("viewCount", 0)),
                "likes": int(s.get("likeCount", 0)),
                "comments": int(s.get("commentCount", 0)),
                "shares": 0,
            }
    return out


def followers() -> int | None:
    resp = _client().channels().list(part="statistics", mine=True).execute()
    items = resp.get("items", [])
    return int(items[0]["statistics"].get("subscriberCount", 0)) if items else None
