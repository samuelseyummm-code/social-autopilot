"""Push-Nachrichten an Handy und Mac über ntfy (https://ntfy.sh)."""
from __future__ import annotations

import os

import requests


def send(title: str, message: str, *, tags: list[str] | None = None, priority: int = 3,
         click: str | None = None, actions: list[dict] | None = None) -> None:
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if not topic:
        print(f"[ntfy aus] {title}: {message}")
        return
    server = os.environ.get("NTFY_SERVER", "https://ntfy.sh").rstrip("/")
    payload = {"topic": topic, "title": title, "message": message, "priority": priority}
    if tags:
        payload["tags"] = tags
    if click:
        payload["click"] = click
    if actions:
        payload["actions"] = actions
    headers = {}
    if os.environ.get("NTFY_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['NTFY_TOKEN']}"
    try:
        requests.post(server, json=payload, headers=headers, timeout=15).raise_for_status()
    except requests.RequestException as e:  # Benachrichtigung darf nie den Job abbrechen
        print(f"[ntfy fehler] {e}")


def dashboard_url() -> str | None:
    return os.environ.get("DASHBOARD_URL") or None
