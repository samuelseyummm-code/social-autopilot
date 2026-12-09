"""Gemeinsame Helfer: Pfade, JSON/YAML, Zeit, Video-Download, Secrets."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
import yaml

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("SOCIAL_DATA_DIR") or ROOT / "data")
DOCS = ROOT / "docs"

POSTS_FILE = ROOT / "posts.yaml"
CONFIG_FILE = ROOT / "config.yaml"
LOG_FILE = DATA / "posts_log.json"
STATS_FILE = DATA / "stats.json"
STATE_FILE = DATA / "state.json"

PLATFORMS = ("youtube", "tiktok", "instagram")


def load_yaml(path: Path, default=None):
    if not path.exists():
        return default
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or default


def save_yaml(path: Path, data) -> None:
    with path.open("w", encoding="utf-8") as f:
        yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False)


def load_json(path: Path, default):
    if not path.exists():
        return default
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    tmp.replace(path)


def config() -> dict:
    return load_yaml(CONFIG_FILE, {})


def tz() -> ZoneInfo:
    return ZoneInfo(config().get("timezone", "Europe/Berlin"))


def now() -> datetime:
    return datetime.now(tz())


def parse_local(ts: str) -> datetime:
    """'2026-12-08 18:00' in der konfigurierten Zeitzone."""
    return datetime.strptime(str(ts), "%Y-%m-%d %H:%M").replace(tzinfo=tz())


def env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Secret/Umgebungsvariable {name} fehlt")
    return value


def has_env(*names: str) -> bool:
    return all(os.environ.get(n, "").strip() for n in names)


def download_video(url: str) -> Path:
    """Lädt das Video in eine temporäre Datei (für YouTube/TikTok-Upload)."""
    fd, name = tempfile.mkstemp(suffix=".mp4")
    os.close(fd)
    path = Path(name)
    with requests.get(url, stream=True, timeout=120) as r:
        r.raise_for_status()
        with path.open("wb") as f:
            for chunk in r.iter_content(chunk_size=1024 * 1024):
                f.write(chunk)
    return path


def fetch_video(item: dict) -> Path:
    """Holt das Video eines Eintrags als temporäre Datei.

    Entweder `video: videos/datei.mp4` (Datei liegt im Repo) oder `video_url:` (Direktlink).
    """
    local = item.get("video")
    if local and not (ROOT / local).is_file():
        import drive  # Video liegt schon in Google Drive
        fid = item.get("drive_id") or drive.index().get(item["id"], {}).get("id")
        if fid:
            fd, name = tempfile.mkstemp(suffix=".mp4")
            os.close(fd)
            return drive.download(fid, Path(name))
    if local:
        src = (ROOT / local).resolve()
        if ROOT.resolve() not in src.parents or not src.is_file():
            raise FileNotFoundError(f"Video nicht gefunden: {local}")
        fd, name = tempfile.mkstemp(suffix=src.suffix or ".mp4")
        os.close(fd)
        shutil.copyfile(src, name)
        return Path(name)
    if item.get("drive_id"):
        import drive
        fd, name = tempfile.mkstemp(suffix=".mp4")
        os.close(fd)
        return drive.download(item["drive_id"], Path(name))
    if item.get("video_url"):
        return download_video(item["video_url"])
    raise ValueError("Eintrag hat weder 'video' noch 'video_url'")


def caption(post: dict, limit: int | None = None) -> str:
    parts = [post.get("title", ""), post.get("description", ""), " ".join(post.get("hashtags", []))]
    text = "\n\n".join(p for p in parts if p).strip()
    return text[:limit] if limit else text


def update_secret(name: str, value: str) -> None:
    """Speichert einen erneuerten Token als GitHub-Secret (braucht GH_PAT in Actions).

    Lokal oder ohne Berechtigung wird nur gewarnt – der alte Token bleibt gültig,
    bis er abläuft.
    """
    repo = os.environ.get("GITHUB_REPOSITORY")
    token = os.environ.get("GH_PAT")
    if not (repo and token):
        print(f"[hinweis] {name} wurde erneuert, kann aber nicht gespeichert werden (GH_PAT fehlt).")
        return
    subprocess.run(
        ["gh", "secret", "set", name, "--repo", repo, "--body", value],
        check=True,
        env={**os.environ, "GH_TOKEN": token},
        capture_output=True,
    )
    print(f"[ok] Secret {name} aktualisiert")
