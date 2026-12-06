"""Instagram: Reels über die Instagram API mit Instagram-Login (graph.instagram.com).

Secrets: IG_USER_ID, IG_ACCESS_TOKEN (Langzeit-Token, scripts/auth_instagram.py)
Rechte: instagram_business_basic, instagram_business_content_publish,
        instagram_business_manage_insights
"""
from __future__ import annotations

import time

import requests

from common import caption, config, env, update_secret


def _base() -> str:
    return f"https://graph.instagram.com/{config()['platforms']['instagram'].get('api_version', 'v23.0')}"


def _req(method: str, path: str, **params) -> dict:
    params["access_token"] = env("IG_ACCESS_TOKEN")
    r = requests.request(method, f"{_base()}{path}", params=params, timeout=60)
    data = r.json()
    if r.status_code >= 400 or "error" in data:
        raise RuntimeError(f"Instagram {path}: {data.get('error', data)}")
    return data


def post(item: dict) -> dict:
    user = env("IG_USER_ID")
    container = _req(
        "POST", f"/{user}/media",
        media_type="REELS",
        video_url=item["video_url"],
        caption=caption(item, 2200),
        share_to_feed=str(config()["platforms"]["instagram"].get("share_to_feed", True)).lower(),
    )["id"]

    status = ""
    for _ in range(60):  # Instagram verarbeitet das Video, max. ~10 Min.
        status = _req("GET", f"/{container}", fields="status_code").get("status_code", "")
        if status in ("FINISHED", "ERROR", "EXPIRED"):
            break
        time.sleep(10)
    if status != "FINISHED":
        raise RuntimeError(f"Instagram-Verarbeitung: {status or 'Timeout'}")

    media_id = _req("POST", f"/{user}/media_publish", creation_id=container)["id"]
    link = _req("GET", f"/{media_id}", fields="permalink").get("permalink")
    return {"remote_id": media_id, "url": link}


def _metric(entry: dict) -> int:
    if "total_value" in entry:
        return int(entry["total_value"].get("value", 0))
    values = entry.get("values") or [{}]
    return int(values[0].get("value", 0))


def video_stats(remote_ids: list[str]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for mid in remote_ids:
        try:
            data = _req("GET", f"/{mid}/insights", metric="views,likes,comments,shares,saved,reach")
        except RuntimeError as e:
            print(f"[instagram] {mid}: {e}")
            continue
        m = {d["name"]: _metric(d) for d in data.get("data", [])}
        out[mid] = {
            "views": m.get("views", 0),
            "likes": m.get("likes", 0),
            "comments": m.get("comments", 0),
            "shares": m.get("shares", 0),
            "saves": m.get("saved", 0),
            "reach": m.get("reach", 0),
        }
    return out


def followers() -> int | None:
    return _req("GET", f"/{env('IG_USER_ID')}", fields="followers_count").get("followers_count")


def refresh_token() -> None:
    """Langzeit-Token (60 Tage) verlängern – läuft täglich mit."""
    r = requests.get(
        "https://graph.instagram.com/refresh_access_token",
        params={"grant_type": "ig_refresh_token", "access_token": env("IG_ACCESS_TOKEN")},
        timeout=30,
    )
    data = r.json()
    if "access_token" in data and data["access_token"] != env("IG_ACCESS_TOKEN"):
        update_secret("IG_ACCESS_TOKEN", data["access_token"])
    elif "error" in data:
        print(f"[instagram] Token-Verlängerung: {data['error']}")
