"""Postet alle fälligen Videos aus posts.yaml. Läuft alle 15 Min. in GitHub Actions."""
from __future__ import annotations

import importlib
import os
import traceback

import notify
from common import (LOG_FILE, POSTS_FILE, STATE_FILE, config, has_env, load_json,
                    load_yaml, now, parse_local, save_json)

REQUIRED = {
    "youtube": ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN"),
    "tiktok": ("TT_CLIENT_KEY", "TT_CLIENT_SECRET", "TT_REFRESH_TOKEN"),
    "instagram": ("IG_USER_ID", "IG_ACCESS_TOKEN"),
}
MAX_ATTEMPTS = 3
LABEL = {"youtube": "YouTube", "tiktok": "TikTok", "instagram": "Instagram"}


def approve_url(post_id: str) -> str | None:
    repo = os.environ.get("GITHUB_REPOSITORY")
    if not repo:
        return None
    return f"https://github.com/{repo}/actions/workflows/approve.yml"


def main() -> None:
    cfg = config()
    posts = load_yaml(POSTS_FILE, []) or []
    log = load_json(LOG_FILE, [])
    state = load_json(STATE_FILE, {})
    asked = set(state.get("approval_requested", []))
    current = now()

    def entries(pid, platform):
        return [e for e in log if e["id"] == pid and e["platform"] == platform]

    for item in posts:
        pid = item["id"]
        if parse_local(item["publish_at"]) > current:
            continue

        todo = []
        for p in item.get("platforms", []):
            if not cfg["platforms"].get(p, {}).get("enabled", False):
                continue
            done = entries(pid, p)
            if any(e["status"] == "ok" for e in done):
                continue
            if len([e for e in done if e["status"] == "error"]) >= MAX_ATTEMPTS:
                continue
            if not has_env(*REQUIRED[p]):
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
                    f"Zum Freigeben den Workflow „Freigeben“ mit ID {pid} starten.",
                    tags=["hourglass"], priority=4, click=url,
                    actions=[{"action": "view", "label": "Freigeben", "url": url}] if url else None,
                )
                asked.add(pid)
            continue

        for p in todo:
            module = importlib.import_module(p)
            entry = {"id": pid, "platform": p, "title": item["title"], "at": current.isoformat()}
            try:
                result = module.post(item)
                entry.update(status="ok", **result)
                notify.send(f"✅ {LABEL[p]}: gepostet", f"„{item['title']}“", tags=["white_check_mark"],
                            click=result.get("url"))
                print(f"[{p}] {pid} gepostet: {result}")
            except Exception as e:  # noqa: BLE001 – jede Plattform unabhängig
                traceback.print_exc()
                entry.update(status="error", error=str(e)[:500])
                tries = len([x for x in entries(pid, p) if x["status"] == "error"]) + 1
                notify.send(f"⚠️ {LABEL[p]}: Upload fehlgeschlagen",
                            f"„{item['title']}“ (Versuch {tries}/{MAX_ATTEMPTS})\n{str(e)[:200]}",
                            tags=["warning"], priority=4)
            log.append(entry)
            save_json(LOG_FILE, log)  # sofort sichern, damit nichts doppelt gepostet wird

    state["approval_requested"] = sorted(asked)
    save_json(STATE_FILE, state)
    save_json(LOG_FILE, log)


if __name__ == "__main__":
    main()
