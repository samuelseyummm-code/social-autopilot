"""Einmaliger Test: Video zu Buffer hochladen und weit in der Zukunft einplanen (wird danach gelöscht)."""
import sys
from datetime import timedelta
sys.path.insert(0, "src")
import buffer, common
from common import config, now

cfg = config()["platforms"]["tiktok"]
vids = sorted(p for p in (common.ROOT / "videos").glob("*.mp4"))
if not vids:
    sys.exit("Kein Video in videos/ zum Testen")
src = vids[0]
print("Test mit", src.name, src.stat().st_size, "Bytes")
asset = buffer.upload_video(src, cfg["buffer_org_id"], "test.mp4")
print("Upload ok, Asset:", asset)
due = now() + timedelta(days=30)
p = buffer.create_post(cfg["buffer_channel_id"], "TEST (wird gelöscht)", asset, due)
print("Post angelegt:", p)
