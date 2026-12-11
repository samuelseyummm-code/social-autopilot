"""Rechnet die Rohdaten in docs/data.json um, das das Dashboard anzeigt."""
from __future__ import annotations

from collections import defaultdict
import os
from datetime import date, datetime, timedelta

from common import (DATA, DOCS, LOG_FILE, PLATFORMS, POSTS_FILE, STATS_FILE, config, has_env,
                    load_json, load_yaml, now, save_json)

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


LABEL = {"youtube": "YouTube", "tiktok": "TikTok", "instagram": "Instagram"}
WD = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
SECRETS = {"youtube": ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN"),
           "tiktok": ("TT_CLIENT_KEY", "TT_CLIENT_SECRET", "TT_REFRESH_TOKEN"),
           "instagram": ("IG_USER_ID", "IG_ACCESS_TOKEN")}


def daily_interactions(snapshots: list[dict], days: int = 14, platform: str | None = None) -> list[int]:
    if platform:
        snapshots = [s for s in snapshots if s["platform"] == platform]
    per_video: dict[tuple, list] = defaultdict(list)
    for s in snapshots:
        per_video[(s["platform"], s["remote_id"])].append(s)
    per_day: dict[str, int] = defaultdict(int)
    for rows in per_video.values():
        rows.sort(key=lambda r: r["date"])
        prev = 0
        for r in rows:
            cur = r.get("likes", 0) + r.get("comments", 0) + r.get("shares", 0)
            per_day[r["date"]] += max(0, cur - prev)
            prev = cur
    end = now().date()
    return [per_day.get((end - timedelta(days=i)).isoformat(), 0) for i in range(days - 1, -1, -1)]


def _pct(cur: int, prev: int) -> str:
    if not prev:
        return "erste Woche" if cur else "noch keine Daten"
    d = round(100 * (cur - prev) / prev)
    return f"{'+' if d >= 0 else '−'}{abs(d)} % zur Vorwoche"


def _report_bullets(report: dict | None, heading: str) -> list[str]:
    text = (report or {}).get("text", "")
    if heading not in text:
        return []
    part = text.split(heading, 1)[1].split("\n## ", 1)[0]
    return [l.strip()[2:].replace("**", "").strip() for l in part.splitlines()
            if l.strip().startswith(("- ", "* "))][:4]


def platform_pages(enabled: list, platforms: dict, daily: list, videos: list, stats: dict) -> dict:
    """Je Plattform eine eigene Statistik-Seite: oben das zuletzt gepostete Video, darunter die 7 Tage."""
    out = {}
    labels = [WD[date.fromisoformat(d["date"]).weekday()] for d in daily[-7:]]
    for p in enabled:
        mine = [v for v in videos if v["platform"] == p and v.get("remote_id") and not v["id"].startswith("test")]
        last = max(mine, key=lambda v: v["posted_at"], default=None)
        inter = daily_interactions(stats["videos"], 14, p)
        views7, views_prev = platforms[p]["views_7d"], platforms[p]["views_prev_7d"]
        fol_d = platforms[p]["followers_7d"]
        out[p] = {
            "label": LABEL[p],
            "last": ({"title": last["title"], "views": last["views"], "likes": last["likes"],
                      "comments": last["comments"], "shares": last["shares"], "url": last["url"],
                      "posted_at": last["posted_at"]} if last else None),
            "followers": platforms[p]["followers"],
            "followersDelta": (f"{'+' if fol_d >= 0 else '−'}{abs(fol_d)} diese Woche" if fol_d is not None else ""),
            "views7": views7, "views7Delta": _pct(views7, views_prev),
            "eng7": sum(inter[-7:]), "eng7Delta": _pct(sum(inter[-7:]), sum(inter[-14:-7])),
            "trend": {"labels": labels, "series": [{"name": LABEL[p], "values": [d[p] for d in daily[-7:]]}]},
            "top": [{"title": v["title"], "value": v["views"]}
                    for v in sorted(mine, key=lambda v: v["views"], reverse=True) if v["views"] > 0][:5],
        }
    return out


def app_block(platforms: dict, daily: list, videos: list, stats: dict, log: list,
              report: dict | None, insights: dict | None) -> dict:
    """Daten genau im Format, das die Web-App (bess.erjedentag) erwartet."""
    import post_due  # spät importieren (braucht learn/notify)

    cfg = config()
    enabled = [p for p in PLATFORMS if cfg.get("platforms", {}).get(p, {}).get("enabled")]
    current = now()
    inter = daily_interactions(stats["videos"])
    reach = sum(platforms[p]["views_7d"] for p in enabled)
    reach_prev = sum(platforms[p]["views_prev_7d"] for p in enabled)
    fol = [platforms[p]["followers"] for p in enabled if platforms[p]["followers"] is not None]
    fol_d = sum(platforms[p]["followers_7d"] or 0 for p in enabled)

    posts = load_yaml(POSTS_FILE, []) or []
    done = {(e["id"], e["platform"]) for e in log if e["status"] == "ok"}
    approvals, scheduled = [], []
    for it in posts:
        if it.get("skip"):
            continue
        when = post_due.due_time(it)
        plats = [p for p in it.get("platforms", []) if p in enabled]
        open_plats = [p for p in plats if (it["id"], p) not in done]
        if not open_plats:
            status = "gepostet"
        elif it.get("approved") or not cfg.get("require_approval"):
            status = "freigegeben"
        else:
            status = "wartet auf Freigabe"
        meta = f"{'Geplant für' if when > current else 'Fällig seit'} {WD[when.weekday()]} " \
               f"{when:%d.%m. %H:%M}" + ("" if len(str(it["publish_at"])) > 10 else " (beste Zeit)")
        row = {"id": it["id"], "title": it.get("title", it["id"]),
               "type": "Post · " + " + ".join(LABEL[p] for p in plats), "meta": meta,
               "body": "\n".join(x for x in [it.get("description", ""),
                                             " ".join(t for t in it.get("hashtags", []) if t != "auto")] if x),
               "status": status, "at": when.isoformat(), "video": it.get("video")}
        if status != "gepostet" and when >= current - timedelta(days=2):
            scheduled.append(row)
        if status == "wartet auf Freigabe" and when <= current + timedelta(days=14):
            approvals.append(row)
    scheduled.sort(key=lambda r: r["at"])

    by_id = {it["id"]: it for it in posts}
    drive_idx = load_json(DATA / "drive_index.json", {})
    drafts = []
    for e in reversed(log):
        if e["platform"] != "tiktok" or e["status"] != "ok" or not e.get("draft") or e["id"].startswith("test"):
            continue
        it = by_id.get(e["id"], {})
        cap = e.get("caption") or "\n\n".join(x for x in [
            it.get("description", ""), " ".join(t for t in it.get("hashtags", []) if t != "auto")] if x)
        drafts.append({"id": e["id"], "title": it.get("title", e.get("title", e["id"])),
                       "at": e["at"], "caption": cap, "video_url": drive_idx.get(e["id"], {}).get("url")})
        if len(drafts) >= 15:
            break

    good = _report_bullets(report, "## Was gut läuft")
    bad = _report_bullets(report, "## Was schlecht läuft")
    ins = (insights or {}).get("platforms", {})
    for p in enabled:
        i = ins.get(p, {})
        if not i.get("ready"):
            continue
        if not good and i.get("best_hours"):
            h = i["best_hours"][0]
            good.append(f"{LABEL[p]}: Posts um {h['key']} Uhr laufen {h['score']:.1f}× so gut")
        good += [f"{LABEL[p]}: „{v['title']}“ ist ein Hit" for v in i.get("hits", [])[:2]]
        bad += [f"{LABEL[p]}: „{v['title']}“ unter Schnitt" for v in i.get("flops", [])[:2]]
    waiting = "Noch zu wenig Daten – ab 4 Videos pro Plattform lerne ich mit."

    last = {}
    for a in stats.get("accounts", []):
        last[a["platform"]] = max(last.get(a["platform"], ""), a["date"])
    handle = cfg.get("handle", "")
    accounts = []
    for p in PLATFORMS:
        on = p in enabled and has_env(*SECRETS[p])
        if p not in enabled:
            sub = "pausiert"
        elif not on:
            sub = "nicht verbunden"
        else:
            sub = "verbunden" + (f" · Zahlen vom {date.fromisoformat(last[p]):%d.%m.}" if p in last else "")
        accounts.append({"name": LABEL[p], "handle": ("@" if p != "youtube" else "") + handle if handle else "",
                         "on": on, "sub": sub})

    labels = [WD[date.fromisoformat(d["date"]).weekday()] for d in daily[-7:]]
    return {
        "demo": False,
        "kpis": {"reach": reach, "reachDelta": _pct(reach, reach_prev),
                 "eng": sum(inter[-7:]), "engDelta": _pct(sum(inter[-7:]), sum(inter[-14:-7])),
                 "followers": sum(fol), "followersDelta": f"{'+' if fol_d >= 0 else '−'}{abs(fol_d)} diese Woche",
                 "planned": sum(1 for r in scheduled if r["at"] <= (current + timedelta(days=14)).isoformat())},
        "trend": {"labels": labels,
                  "series": [{"name": LABEL[p], "values": [d[p] for d in daily[-7:]]} for p in enabled]},
        "good": good[:4] or [waiting], "bad": bad[:4] or [waiting],
        "top": [{"title": f"{v['title']} ({LABEL[v['platform']]})", "value": v["views"]}
                for v in videos if v["views"] > 0][:5],
        "accounts": accounts, "approvals": approvals, "scheduled": scheduled[:20],
        "tiktok_drafts": drafts,
        "pages": platform_pages(enabled, platforms, daily, videos, stats),
        "learned": (insights or {}).get("learnings", [])[:5],
        "updated": current.isoformat(timespec="minutes"),
    }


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
            "remote_id": e.get("remote_id"),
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
        "app": app_block(platforms, daily, videos, stats, log, report, load_json(DATA / "insights.json", None)),
        "errors": [e for e in log if e["status"] == "error"][-10:],
    }
    save_json(DOCS / os.environ.get("DASHBOARD_FILE", "data.json"), data)
    print(f"Dashboard-Daten: {len(videos)} Videos")
    return data


if __name__ == "__main__":
    main()
