"""TikTok über Buffer: Video zu Buffer hochladen und dort für die Uhrzeit einplanen.

Secret: BUFFER_API_KEY (Buffer -> Einstellungen -> API, Rechte: Beiträge + Medien-Upload)
Config: platforms.tiktok.buffer_channel_id / buffer_org_id
"""
from __future__ import annotations

import base64
import json
import time
from datetime import timedelta

import requests

from common import caption, config, env, fetch_video, now

API = "https://api.buffer.com"
UPLOADS = "https://uploads.buffer.com"


class Deferred(Exception):
    """Buffer nimmt gerade nichts an (z.B. Limit geplanter Posts) – später erneut versuchen, kein Fehlversuch."""


def _auth() -> dict:
    return {"Authorization": f"Bearer {env('BUFFER_API_KEY')}"}


def _b64(s: str) -> str:
    return base64.b64encode(s.encode()).decode()


def _gql(query: str) -> dict:
    r = requests.post(API, json={"query": query}, headers={**_auth(), "Content-Type": "application/json"}, timeout=60)
    try:
        data = r.json()
    except ValueError:
        raise RuntimeError(f"Buffer: Antwort ohne JSON ({r.status_code}): {r.text[:200]}")
    if r.status_code >= 400 or data.get("errors"):
        raise RuntimeError(f"Buffer-API {r.status_code}: {json.dumps(data.get('errors') or data)[:400]}")
    return data["data"]


def upload_video(path, org_id: str, name: str) -> str:
    size = path.stat().st_size
    with path.open("rb") as f:
        r = requests.post(
            f"{UPLOADS}/uploads", data=f, timeout=600,
            headers={**_auth(), "Tus-Resumable": "1.0.0", "Content-Type": "application/offset+octet-stream",
                     "Upload-Length": str(size),
                     "Upload-Metadata": f"filename {_b64(name)},organizationId {_b64(org_id)}"},
        )
    if r.status_code >= 400:
        raise RuntimeError(f"Buffer-Upload {r.status_code}: {r.text[:300]}")
    asset = r.json()
    wait = 5
    for _ in range(12):
        if asset.get("status") == "ready":
            return asset["id"]
        if asset.get("status") == "failed":
            raise RuntimeError("Buffer-Upload: Verarbeitung fehlgeschlagen")
        time.sleep(wait)
        wait = min(wait * 2, 60)
        d = _gql('query { assets(input: {organizationId: %s, ids: [%s]}) { edges { node { id status type } } } }'
                 % (json.dumps(org_id), json.dumps(asset["id"])))
        edges = d["assets"]["edges"]
        if edges:
            asset["status"] = edges[0]["node"]["status"]
    raise RuntimeError("Buffer-Upload: Video wurde nicht rechtzeitig fertig")


def create_post(channel_id: str, text: str, asset_id: str, due) -> dict:
    due = max(due, now() + timedelta(minutes=3))  # Buffer verlangt eine Zeit in der Zukunft
    q = ('mutation { createPost(input: {text: %s, channelId: %s, schedulingType: automatic, '
         'mode: customScheduled, dueAt: %s, assets: [{video: {id: %s}}]}) { '
         '... on PostActionSuccess { post { id dueAt } } ... on MutationError { message } } }'
         % (json.dumps(text), json.dumps(channel_id), json.dumps(due.isoformat()), json.dumps(asset_id)))
    res = _gql(q)["createPost"]
    if "message" in res:
        msg = res["message"]
        if any(w in msg.lower() for w in ("limit", "maximum", "upgrade", "too many")):
            raise Deferred(msg)
        raise RuntimeError(f"Buffer: {msg}")
    return res["post"]


def post(item: dict, due) -> dict:
    cfg = config()["platforms"]["tiktok"]
    org, channel = cfg["buffer_org_id"], cfg["buffer_channel_id"]
    path = fetch_video(item)
    try:
        asset_id = upload_video(path, org, f"{item['id']}.mp4")
    finally:
        path.unlink(missing_ok=True)
    p = create_post(channel, caption(item, 2200), asset_id, due)
    return {"remote_id": None, "buffer_post_id": p["id"], "scheduled": True,
            "scheduled_for": p.get("dueAt"), "url": None}
