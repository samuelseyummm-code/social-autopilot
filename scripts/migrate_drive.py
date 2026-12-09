"""Einmalig: alle Videos aus dem Repo nach Google Drive (sortiert) und lokal löschen."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import drive
from common import POSTS_FILE, LOG_FILE, ROOT, load_yaml, config

posts = load_yaml(POSTS_FILE, []) or []
log = json.loads(Path(LOG_FILE).read_text())
cfg = config()
assert drive.enabled(), "Drive nicht erreichbar"
idx = drive.index()
for item in posts:
    v = item.get("video")
    if not v or not (ROOT / v).is_file() or item["id"] in idx:
        continue
    plats = [p for p in item.get("platforms", []) if cfg["platforms"].get(p, {}).get("enabled")]
    oks = {e["platform"]: e["at"] for e in log if e["id"] == item["id"] and e["status"] == "ok"}
    if plats and all(p in oks for p in plats):
        drive.archive(item, max(oks.values())[:7])
    else:
        target = f"Geplant/{item.get('niche') or 'sonstige'}"
        res = drive.upload(ROOT / v, target, f"{item['id']}.mp4")
        idx = drive.index()
        idx[item["id"]] = {"id": res["id"], "url": res.get("webViewLink"), "status": "geplant", "folder": target}
        drive.save_index(idx)
        (ROOT / v).unlink()
        print(f"[drive] {item['id']} -> {target}")
# Videos ohne Eintrag (Reste)
left = [p.name for p in (ROOT / "videos").glob("*.mp4")]
print("übrig im Repo:", left)
