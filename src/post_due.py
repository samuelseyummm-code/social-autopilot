"""Postet alle fälligen Videos aus posts.yaml. Läuft alle 15 Min. in GitHub Actions."""
from __future__ import annotations

import importlib
import os
import traceback
from datetime import timedelta

import anruf
import learn
import notify
from common import (caption as post_caption, LOG_FILE, POSTS_FILE, STATE_FILE, config, has_env, load_json,
                    load_yaml, now, parse_local, save_json)

REQUIRED = {
    "youtube": ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN"),
    "tiktok": ("TT_CLIENT_KEY", "TT_CLIENT_SECRET", "TT_REFRESH_TOKEN"),  # bei mode: buffer -> BUFFER_API_KEY
    "instagram": ("IG_USER_ID", "IG_ACCESS_TOKEN"),
}
MAX_ATTEMPTS = 3
LABEL = {"youtube": "YouTube", "tiktok": "TikTok", "instagram": "Instagram"}


def approve_url(post_id: str) -> str | None:
    app = notify.dashboard_url()
    if app:
        return app.split("#")[0] + "#approvals"
    repo = os.environ.get("GITHUB_REPOSITORY")
    if not repo:
        return None
    return f"https://github.com/{repo}/actions/workflows/approve.yml"


def due_time(item: dict):
    """publish_at "2026-12-08 18:00" = feste Zeit; nur "2026-12-08" = beste gelernte Uhrzeit."""
    raw = str(item["publish_at"]).strip()
    if len(raw) == 10:
        hour = learn.best_hour(item.get("platforms", []), config().get("default_hour", 18))
        raw = f"{raw} {hour:02d}:00"
    return parse_local(raw)


def with_learned_hashtags(item: dict) -> dict:
    """'auto' in den Hashtags wird durch die bisher stärksten Hashtags ersetzt."""
    tags = list(item.get("hashtags", []))
    if "auto" not in tags:
        return item
    tags = [t for t in tags if t != "auto"]
    tags += [t for t in learn.best_hashtags(item.get("platforms", []), niche=item.get("niche")) if t not in tags]
    return {**item, "hashtags": tags}


def archive_posted(posts: list, log: list, cfg: dict, current) -> None:
    """Fertig gepostete Videos nach Google Drive (Gepostet/<Monat>/<Nische>) und aus dem Repo nehmen."""
    try:
        import drive
        if not drive.enabled():
            return
        for item in posts:
            plats = [p for p in item.get("platforms", []) if cfg["platforms"].get(p, {}).get("enabled")]
            oks = {e["platform"]: e["at"] for e in log if e["id"] == item["id"] and e["status"] == "ok"}
            if plats and all(p in oks for p in plats):
                drive.archive(item, max(oks.values())[:7])
    except Exception as e:  # noqa: BLE001 – Ablage darf das Posten nie stören
        print(f"[drive] Archivieren fehlgeschlagen: {str(e)[:200]}")


def main() -> None:
    cfg = config()
    posts = load_yaml(POSTS_FILE, []) or []
    log = load_json(LOG_FILE, [])
    state = load_json(STATE_FILE, {})
    asked = set(state.get("approval_requested", []))
    current = now()

    def entries(pid, platform):
        return [e for e in log if e["id"] == pid and e["platform"] == platform]

    tt = cfg["platforms"].get("tiktok", {})
    via_buffer = tt.get("enabled") and tt.get("mode") == "buffer"
    horizon = current + timedelta(hours=float(tt.get("buffer_lookahead_hours", 30))) if via_buffer else current
    posted_items = 0
    max_items = int(os.environ.get("MAX_ITEMS_PER_RUN") or 2)  # nachholen ohne Spam-Welle
    for item in sorted(posts, key=due_time):
        pid = item["id"]
        due = due_time(item)
        if item.get("skip") or due > horizon:
            continue
        if posted_items >= max_items:
            print(f"[post] Limit {max_items} pro Lauf erreicht – Rest beim nächsten Lauf.")
            break

        todo = []
        for p in item.get("platforms", []):
            if not cfg["platforms"].get(p, {}).get("enabled", False):
                continue
            buf = p == "tiktok" and via_buffer
            if due > current and not buf:
                continue  # nur Buffer plant im Voraus ein
            done = entries(pid, p)
            if any(e["status"] == "ok" for e in done):
                continue
            if len([e for e in done if e["status"] == "error"]) >= MAX_ATTEMPTS:
                continue
            if not has_env(*(("BUFFER_API_KEY",) if buf else REQUIRED[p])):
                print(f"[{p}] Zugangsdaten fehlen – {pid} übersprungen")
                continue
            todo.append(p)
        if not todo:
            continue

        if cfg.get("require_approval") and not item.get("approved"):
            if pid not in asked:
                url = approve_url(pid)
                notify.send(
                    "Freigabe nötig",
                    f"„{item['title']}“ ist fällig für {', '.join(LABEL[p] for p in todo)}.\n"
                    "Tippe hier, um es in der App zu genehmigen oder abzulehnen.",
                    tags=["hourglass"], priority=4, click=url,
                    actions=[{"action": "view", "label": "Freigeben", "url": url}] if url else None,
                )
                asked.add(pid)
            continue

        posted_items += 1
        for p in todo:
            module = importlib.import_module(p)
            entry = {"id": pid, "platform": p, "title": item["title"], "at": current.isoformat()}
            try:
                final = with_learned_hashtags(item)
                result = module.post(final, due) if p == "tiktok" else module.post(final)
                entry.update(status="ok", **result)
                if result.get("draft"):
                    entry["caption"] = post_caption(final)
                if result.get("draft"):
                    notify.send(f"📥 {LABEL[p]}: Entwurf bereit",
                                f"„{item['title']}“ liegt in deiner {LABEL[p]}-App. Öffnen, Caption "
                                f"einfügen und auf Posten tippen:\n{post_caption(item)}",
                                tags=["inbox_tray"], priority=4)
                elif result.get("scheduled"):
                    notify.send(f"🗓️ {LABEL[p]}: in Buffer eingeplant",
                                f"„{item['title']}“ – Buffer postet es um {due.strftime('%d.%m. %H:%M')}.",
                                tags=["calendar"], priority=2)
                else:
                    notify.send(f"✅ {LABEL[p]}: gepostet", f"„{item['title']}“", tags=["white_check_mark"],
                                click=result.get("url"))
                print(f"[{p}] {pid} gepostet: {result}")
            except Exception as e:  # noqa: BLE001 – jede Plattform unabhängig
                if type(e).__name__ == "Deferred":  # Buffer voll (Limit) – kein Fehlversuch, später wieder
                    print(f"[{p}] {pid} zurückgestellt: {e}")
                    continue
                traceback.print_exc()
                entry.update(status="error", error=str(e)[:500])
                tries = len([x for x in entries(pid, p) if x["status"] == "error"]) + 1
                notify.send(f"⚠️ {LABEL[p]}: Upload fehlgeschlagen",
                            f"„{item['title']}“ (Versuch {tries}/{MAX_ATTEMPTS})\n{str(e)[:200]}",
                            tags=["warning"], priority=4)
                if tries >= MAX_ATTEMPTS:  # endgültig gescheitert -> Notfall
                    anruf.anrufen(f"{LABEL[p]}: Das Video {item['title']} konnte nach "
                                  f"{MAX_ATTEMPTS} Versuchen nicht hochgeladen werden.")
            log.append(entry)
            save_json(LOG_FILE, log)  # sofort sichern, damit nichts doppelt gepostet wird

    archive_posted(posts, log, cfg, current)
    state["approval_requested"] = sorted(asked)
    save_json(STATE_FILE, state)
    save_json(LOG_FILE, log)


if __name__ == "__main__":
    main()
