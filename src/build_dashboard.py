"""Rechnet die Rohdaten in docs/data.json um, das das Dashboard anzeigt."""
from __future__ import annotations

from collections import defaultdict
import os
from datetime import datetime, timedelta

from common import (DATA, DOCS, LOG_FILE, PLATFORMS, STATS_FILE, load_json, now, save_json)

REPORT_FILE = DATA / "report.json"


def daily_views(snapshots: list[dict], days: int = 30) -> list[dict]:
    """Kumulierte Aufrufe je Video -> neue Aufrufe pro Tag und Plattform."""
    per_video: dict[tuple, list] = defaultdict(list)
    for s in snapshots:
        per_video[(s["platform"], s["remote_id"])].append(s)
    per_day: dict[str, dict] = defaultdict(lambda: {p: 0 for p in PLATFORMS})
    for (platform, _), rows in per_video.items():
        rows.sort(key=lambda r: r["date"])
        prev = 0
        for r in rows:
            per_day[r["date"]][platform] += max(0, r["views"] - prev)
            prev = r["views"]
    end = now().date()
    out = []
    for i in range(days - 1, -1, -1):
        d = (end - timedelta(days=i)).isoformat()
        out.append({"date": d, **per_day.get(d, {p: 0 for p in PLATFORMS})})
    return out


def main() -> dict:
    log = load_json(LOG_FILE, [])
    stats = load_json(STATS_FILE, {"videos": [], "accounts": []})
    report = load_json(REPORT_FILE, None)

    latest: dict[tuple, dict] = {}
    for s in sorted(stats["videos"], key=lambda s: s["date"]):
        latest[(s["platform"], s["remote_id"])] = s

    videos = []
    for e in log:
        if e["status"] != "ok":
            continue
        s = latest.get((e["platform"], e.get("remote_id")), {})
        views = s.get("views", 0)
        inter = s.get("likes", 0) + s.get("comments", 0) + s.get("shares", 0)
        videos.append({
            "id": e["id"], "title": e["title"], "platform": e["platform"], "url": e.get("url"),
            "posted_at": e["at"], "views": views, "likes": s.get("likes", 0),
            "comments": s.get("comments", 0), "shares": s.get("shares", 0),
            "engagement": round(100 * inter / views, 1) if views else 0.0,
        })
    videos.sort(key=lambda v: v["views"], reverse=True)

    daily = daily_views(stats["videos"])
    week_ago = (now().date() - timedelta(days=7)).isoformat()
    platforms = {}
    for p in PLATFORMS:
        acc = sorted((a for a in stats["accounts"] if a["platform"] == p), key=lambda a: a["date"])
        old = [a for a in acc if a["date"] <= week_ago]
        followers = acc[-1]["followers"] if acc else None
        base = old[-1]["followers"] if old else (acc[0]["followers"] if acc else None)
        platforms[p] = {
            "followers": followers,
            "followers_7d": (followers - base) if followers is not None and base is not None else None,
            "views_7d": sum(d[p] for d in daily[-7:]),
            "views_prev_7d": sum(d[p] for d in daily[-14:-7]),
            "posts": sum(1 for v in videos if v["platform"] == p),
        }

    by_hour: dict[int, list] = defaultdict(list)
    for v in videos:
        by_hour[datetime.fromisoformat(v["posted_at"]).hour].append(v["views"])
    hours = [{"hour": h, "avg_views": round(sum(vs) / len(vs)), "posts": len(vs)}
             for h, vs in sorted(by_hour.items())]

    data = {
        "generated_at": now().isoformat(timespec="minutes"),
        "platforms": platforms,
        "daily": daily,
        "videos": videos,
        "hours": hours,
        "report": report,
        "insights": load_json(DATA / "insights.json", None),
        "errors": [e for e in log if e["status"] == "error"][-10:],
    }
    save_json(DOCS / os.environ.get("DASHBOARD_FILE", "data.json"), data)
    print(f"Dashboard-Daten: {len(videos)} Videos")
    return data


if __name__ == "__main__":
    main()
