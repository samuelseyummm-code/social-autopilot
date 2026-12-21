"""Lern-Schleife: wertet aus, welche Videos gut oder schlecht laufen, merkt sich das
und nutzt es für die nächsten Posts (beste Uhrzeit, beste Hashtags).

Fair vergleichen: jedes Video wird mit seinen Aufrufen nach RATE_AFTER_DAYS Tagen
bewertet und mit dem Median der eigenen Plattform verglichen.
"""
from __future__ import annotations

import statistics
from collections import defaultdict
from datetime import date, datetime

import notify
from common import (DATA, LOG_FILE, PLATFORMS, POSTS_FILE, STATE_FILE, STATS_FILE, load_json,
                    load_yaml, now, save_json)

INSIGHTS_FILE = DATA / "insights.json"
RATE_AFTER_DAYS = 3
MIN_VIDEOS = 4          # erst ab so vielen bewerteten Videos pro Plattform wird gelernt
HIT, FLOP = 2.0, 0.5    # Faktor zum Median
WEEKDAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
LABEL = {"youtube": "YouTube", "tiktok": "TikTok", "instagram": "Instagram"}


def _views_after(rows: list[dict], posted: date, days: int) -> int | None:
    """Aufrufe am ersten Messtag, der mindestens `days` Tage nach dem Posten liegt."""
    for r in sorted(rows, key=lambda r: r["date"]):
        if (date.fromisoformat(r["date"]) - posted).days >= days:
            return r["views"]
    return None


def rated_videos(log: list, stats: dict, posts: list) -> list[dict]:
    by_id = {p["id"]: p for p in posts}
    snaps: dict[tuple, list] = defaultdict(list)
    for s in stats.get("videos", []):
        snaps[(s["platform"], s["remote_id"])].append(s)
    out = []
    for e in log:
        if e["status"] != "ok" or not e.get("remote_id"):
            continue
        at = datetime.fromisoformat(e["at"])
        views = _views_after(snaps[(e["platform"], e["remote_id"])], at.date(), RATE_AFTER_DAYS)
        if views is None:
            continue
        item = by_id.get(e["id"], {})
        out.append({
            "id": e["id"], "platform": e["platform"], "title": e["title"],
            "hour": at.hour, "weekday": at.weekday(),
            "hashtags": [h.lower() for h in item.get("hashtags", []) if h != "auto"],
            "title_len": len(e["title"]), "views": views, "niche": item.get("niche"), "style": item.get("style"),
        })
    return out


def _rank(groups: dict, min_n: int = 2) -> list[dict]:
    rows = [{"key": k, "score": round(statistics.mean(v), 2), "n": len(v)}
            for k, v in groups.items() if len(v) >= min_n]
    return sorted(rows, key=lambda r: r["score"], reverse=True)


def analyse(videos: list[dict]) -> dict:
    result = {}
    for p in PLATFORMS:
        vs = [v for v in videos if v["platform"] == p]
        if len(vs) < MIN_VIDEOS:
            result[p] = {"rated": len(vs), "ready": False}
            continue
        median = statistics.median(v["views"] for v in vs) or 1
        for v in vs:
            v["score"] = round(v["views"] / median, 2)
        hours, days, tags, length, niches, styles = (defaultdict(list) for _ in range(6))
        ntags = defaultdict(lambda: defaultdict(list))  # Hashtags je Thema
        for v in vs:
            if v.get("niche"):
                niches[v["niche"]].append(v["score"])
            if v.get("style"):
                styles[v["style"]].append(v["score"])
            hours[v["hour"]].append(v["score"])
            days[WEEKDAYS[v["weekday"]]].append(v["score"])
            for t in v["hashtags"]:
                tags[t].append(v["score"])
                if v.get("niche"):
                    ntags[v["niche"]][t].append(v["score"])
            length["kurz (≤40 Zeichen)" if v["title_len"] <= 40 else "lang (>40 Zeichen)"].append(v["score"])
        result[p] = {
            "rated": len(vs), "ready": True, "median_views": median,
            "best_hours": _rank(hours)[:3],
            "best_weekdays": _rank(days)[:3],
            "best_hashtags": _rank(tags)[:5],
            "best_hashtags_by_niche": {k: _rank(d)[:5] for k, d in ntags.items()},
            "worst_hashtags": _rank(tags)[-3:][::-1] if len(_rank(tags)) > 5 else [],
            "title_length": _rank(length, 1),
            "best_niches": _rank(niches, 1),
            "best_styles": _rank(styles, 1),
            "hits": [v for v in vs if v["score"] >= HIT],
            "flops": [v for v in vs if v["score"] <= FLOP],
        }
    return result


def _flop_hint(v: dict, info: dict) -> str:
    best = info.get("best_hours") or []
    if best and v["hour"] not in [b["key"] for b in best[:2]]:
        return f"Gepostet um {v['hour']} Uhr – bei dir laufen {best[0]['key']} Uhr-Posts am besten."
    good = [t["key"] for t in info.get("best_hashtags", [])[:3]]
    if good and not set(good) & set(v["hashtags"]):
        return f"Keiner deiner stärksten Hashtags dabei ({', '.join(good)})."
    return "Ich schaue mir das im Wochenbericht genauer an."


def notify_flops(analysis: dict, state: dict) -> None:
    seen = set(state.get("flop_alerts", []))
    for p, info in analysis.items():
        for v in info.get("flops", []):
            key = f"{p}:{v['id']}"
            if key in seen:
                continue
            notify.send(f"📉 {LABEL[p]}: läuft schwächer",
                        f"„{v['title']}“ hat nach {RATE_AFTER_DAYS} Tagen {v['views']} Aufrufe "
                        f"(nur {v['score']:.1f}× dein Durchschnitt). {_flop_hint(v, info)}",
                        tags=["chart_with_downwards_trend"])
            seen.add(key)
    state["flop_alerts"] = sorted(seen)


def best_hour(platforms: list[str], default: int = 18) -> int:
    """Beste gelernte Uhrzeit für die Plattformen eines Posts (sonst Standard)."""
    ins = load_json(INSIGHTS_FILE, {}).get("platforms", {})
    for p in platforms:
        hours = ins.get(p, {}).get("best_hours") or []
        if hours and hours[0]["score"] > 1.0:
            return int(hours[0]["key"])
    return default


def best_hashtags(platforms: list[str], n: int = 3, niche: str | None = None) -> list[str]:
    """Stärkste Hashtags – nur aus Videos desselben Themas (sonst landet #haushalt unter Glaubens-Videos)."""
    if not niche:
        return []
    ins = load_json(INSIGHTS_FILE, {}).get("platforms", {})
    out: list[str] = []
    for p in platforms:
        for t in (ins.get(p, {}).get("best_hashtags_by_niche") or {}).get(niche) or []:
            if t["score"] > 1.0 and t["key"] not in out:
                out.append(t["key"])
    return out[:n]


def niche_scores() -> dict[str, float]:
    """Durchschnittliche Leistung je Thema (Nische) über alle Plattformen, 1.0 = normal."""
    ins = load_json(INSIGHTS_FILE, {}).get("platforms", {})
    acc: dict[str, list] = defaultdict(list)
    for info in ins.values():
        for r in info.get("best_niches") or []:
            acc[r["key"]].extend([r["score"]] * r["n"])
    return {k: round(statistics.mean(v), 2) for k, v in acc.items() if len(v) >= 2}


def hints_for(niche: str) -> str:
    """Kurze Lern-Hinweise für den Skript-Schreiber (Hits, Flops, Erkenntnisse)."""
    ins = load_json(INSIGHTS_FILE, {})
    posts = {p["id"]: p for p in (load_yaml(POSTS_FILE, []) or [])}
    hits, flops = [], []
    for info in ins.get("platforms", {}).values():
        for v in info.get("hits", []):
            if posts.get(v["id"], {}).get("niche") == niche and v["title"] not in hits:
                hits.append(v["title"])
        for v in info.get("flops", []):
            if posts.get(v["id"], {}).get("niche") == niche and v["title"] not in flops:
                flops.append(v["title"])
    parts = []
    if hits:
        parts.append("Diese Videos liefen besonders gut – ähnliche Hooks/Themen nutzen: " + "; ".join(hits[:5]))
    if flops:
        parts.append("Diese liefen schlecht – anderen Ansatz wählen: " + "; ".join(flops[:5]))
    learned = [l["text"] for l in ins.get("learnings", [])[:5]]
    if learned:
        parts.append("Erkenntnisse aus den Wochenberichten: " + " | ".join(learned))
    return " ".join(parts)


def main() -> dict:
    log = load_json(LOG_FILE, [])
    stats = load_json(STATS_FILE, {"videos": [], "accounts": []})
    posts = load_yaml(POSTS_FILE, []) or []
    state = load_json(STATE_FILE, {})
    analysis = analyse(rated_videos(log, stats, posts))
    notify_flops(analysis, state)
    save_json(STATE_FILE, state)
    old = load_json(INSIGHTS_FILE, {})
    insights = {"updated": now().isoformat(timespec="minutes"), "platforms": analysis,
                "learnings": old.get("learnings", [])}
    save_json(INSIGHTS_FILE, insights)
    ready = [p for p, i in analysis.items() if i.get("ready")]
    print(f"[lernen] bewertet: { {p: i['rated'] for p, i in analysis.items()} }, aktiv für: {ready or 'noch keine'}")
    return insights


def remember(points: list[str]) -> None:
    """Speichert Erkenntnisse aus dem Wochenbericht (max. 20, neueste zuerst)."""
    ins = load_json(INSIGHTS_FILE, {"platforms": {}, "learnings": []})
    today = now().date().isoformat()
    new = [{"date": today, "text": p} for p in points if p.strip()]
    ins["learnings"] = (new + ins.get("learnings", []))[:20]
    save_json(INSIGHTS_FILE, ins)


if __name__ == "__main__":
    main()
