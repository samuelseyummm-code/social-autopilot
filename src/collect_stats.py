"""Holt täglich die Zahlen aller geposteten Videos und die Follower-Zahlen."""
from __future__ import annotations

import importlib
import statistics

import build_dashboard
import learn
import notify
from common import (LOG_FILE, PLATFORMS, STATE_FILE, STATS_FILE, has_env, load_json, now,
                    save_json)
from post_due import LABEL, REQUIRED


def main() -> None:
    log = load_json(LOG_FILE, [])
    stats = load_json(STATS_FILE, {"videos": [], "accounts": []})
    state = load_json(STATE_FILE, {})
    today = now().date().isoformat()

    for p in PLATFORMS:
        if not has_env(*REQUIRED[p]):
            print(f"[{p}] keine Zugangsdaten – übersprungen")
            continue
        module = importlib.import_module(p)
        if p == "instagram":
            module.refresh_token()
        ids = sorted({e["remote_id"] for e in log
                      if e["platform"] == p and e["status"] == "ok" and e.get("remote_id")})
        try:
            numbers = module.video_stats(ids) if ids else {}
            fol = module.followers()
        except Exception as e:  # noqa: BLE001
            notify.send(f"⚠️ {LABEL[p]}: Zahlen nicht abrufbar", str(e)[:200], tags=["warning"])
            print(f"[{p}] Fehler: {e}")
            continue

        stats["videos"] = [s for s in stats["videos"]
                           if not (s["platform"] == p and s["date"] == today and s["remote_id"] in numbers)]
        for rid, n in numbers.items():
            stats["videos"].append({"date": today, "platform": p, "remote_id": rid, **n})
        if fol is not None:
            stats["accounts"] = [a for a in stats["accounts"] if not (a["platform"] == p and a["date"] == today)]
            stats["accounts"].append({"date": today, "platform": p, "followers": fol})
        print(f"[{p}] {len(numbers)} Videos, {fol} Follower")

    save_json(STATS_FILE, stats)
    alert_hits(stats, log, state)
    save_json(STATE_FILE, state)
    learn.main()
    build_dashboard.main()


def alert_hits(stats: dict, log: list, state: dict) -> None:
    """Meldet einmalig Videos, die mehr als doppelt so gut laufen wie der Median."""
    seen = set(state.get("hit_alerts", []))
    latest: dict[tuple, dict] = {}
    for s in sorted(stats["videos"], key=lambda s: s["date"]):
        latest[(s["platform"], s["remote_id"])] = s
    titles = {(e["platform"], e.get("remote_id")): e["title"] for e in log if e["status"] == "ok"}
    for p in PLATFORMS:
        views = [v["views"] for (pl, _), v in latest.items() if pl == p]
        if len(views) < 4:
            continue
        median = statistics.median(views)
        for (pl, rid), v in latest.items():
            key = f"{pl}:{rid}"
            if pl == p and median > 0 and v["views"] >= 2 * median and key not in seen:
                factor = v["views"] / median
                notify.send(f"🔥 {LABEL[p]}: läuft überdurchschnittlich",
                            f"„{titles.get((pl, rid), rid)}“ hat {v['views']:,} Aufrufe – "
                            f"{factor:.1f}× so viele wie dein Durchschnitt.".replace(",", "."),
                            tags=["fire"], click=notify.dashboard_url())
                seen.add(key)
    state["hit_alerts"] = sorted(seen)


if __name__ == "__main__":
    main()
