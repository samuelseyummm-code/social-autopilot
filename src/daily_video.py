"""Video-Bot: erstellt jeden Tag ein neues Kurzvideo (Skript, Stimme, Untertitel, Rendern)
und plant es in posts.yaml ein – mit Caption und Hashtags. Läuft in GitHub Actions.

Thema (Nische): abwechselnd glaube / lifehack / gym. Sobald genug Zahlen da sind,
kommt die Nische, die bei deinen Zuschauern am besten läuft, öfter dran.
"""
from __future__ import annotations

import json
import os
import random
import shutil
import subprocess
import sys
from datetime import timedelta

import learn
import notify
from common import POSTS_FILE, ROOT, config, load_yaml, now

GEN = ROOT / "generator"
NICHES = ["glaube", "lifehack", "gym"]
DAYS_AHEAD = 2  # plant höchstens so weit im Voraus


def planned_dates(posts: list) -> set[str]:
    return {str(p["publish_at"])[:10] for p in posts if not p.get("skip")}


def target_date(posts: list) -> str | None:
    taken = planned_dates(posts)
    today = now().date()
    for i in range(DAYS_AHEAD + 1):
        d = (today + timedelta(days=i)).isoformat()
        if d not in taken:
            return d
    return None


def pick_niche(posts: list) -> str:
    forced = os.environ.get("NICHE", "").strip()
    if forced in NICHES:
        return forced
    recent = [p.get("niche") for p in posts if p.get("niche") in NICHES][-len(NICHES):]
    rotation = next((n for n in NICHES if n not in recent), None)
    if rotation is None:  # alle kamen zuletzt dran -> die am längsten nicht gemacht
        rotation = min(NICHES, key=lambda n: max(i for i, p in enumerate(posts) if p.get("niche") == n))
    scores = learn.niche_scores()
    if scores and random.random() < 0.5:  # halbe Zeit: das, was am besten läuft
        best = max(scores, key=scores.get)
        if scores[best] > 1.1 and best in NICHES:
            print(f"[bot] Nische nach Leistung: {best} ({scores[best]}×)")
            return best
    return rotation


def yaml_q(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)


def main() -> None:
    posts = load_yaml(POSTS_FILE, []) or []
    date = os.environ.get("TARGET_DATE") or target_date(posts)
    if not date:
        print(f"[bot] Die nächsten {DAYS_AHEAD + 1} Tage sind schon verplant – heute kein neues Video.")
        return
    niche = pick_niche(posts)
    hints = learn.hints_for(niche)
    print(f"[bot] Neues {niche}-Video für {date}" + (f" | Hinweise: {hints[:200]}" if hints else ""))

    out = ROOT / "tmp" / "gen"
    out.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "GEN_OUT": str(out), "GEN_HISTORY": str(GEN / "history.json")}
    cmd = [sys.executable, str(GEN / "make_video.py"), niche] + (["--hints", hints] if hints else [])
    if os.environ.get("TOPIC"):
        cmd += ["--topic", os.environ["TOPIC"]]
    res = subprocess.run(cmd, env=env, stdout=subprocess.PIPE, text=True)
    if res.returncode != 0:
        notify.send("⚠️ Video-Bot: kein Video heute",
                    "Beim Erstellen ist etwas schiefgegangen (z. B. Tageslimit der Stimme). "
                    "Ich versuche es morgen wieder.", tags=["warning"])
        raise SystemExit(res.returncode)
    video = res.stdout.strip().splitlines()[-1]
    job = os.path.dirname(video)
    script = json.load(open(os.path.join(job, "script.json"), encoding="utf8"))
    style = json.load(open(os.path.join(job, "timeline.json"), encoding="utf8")).get("style", "")

    pid = os.path.basename(job).split("_", 3)[-1]  # <slug> ohne Datum/Nische
    if any(p["id"] == pid for p in posts):
        pid = f"{pid}-{now():%m%d}"
    dest = ROOT / "videos" / f"{pid}.mp4"
    dest.parent.mkdir(exist_ok=True)
    shutil.copy(video, dest)

    tags = [t if t.startswith("#") else "#" + t for t in script.get("hashtags", [])][:6] + ["auto"]
    cfg = config()
    plats = [p for p in ("youtube", "tiktok") if cfg["platforms"].get(p, {}).get("enabled")]
    entry = (f"\n- id: {pid}\n  video: videos/{pid}.mp4\n  niche: {niche}\n  style: {style or 'emoji'}\n"
             f"  title: {yaml_q(script['title'])}\n  description: {yaml_q(script['caption'].strip())}\n"
             f"  hashtags: {json.dumps(tags, ensure_ascii=False)}\n  platforms: [{', '.join(plats)}]\n"
             f"  publish_at: \"{date}\"\n  approved: {'false' if cfg.get('require_approval') else 'true'}\n")
    text = POSTS_FILE.read_text(encoding="utf8").rstrip() + "\n" + entry
    POSTS_FILE.write_text(text, encoding="utf8")
    load_yaml(POSTS_FILE)  # prüft, dass die Datei gültig bleibt

    url = notify.dashboard_url()
    notify.send(f"🎬 Neues Video fertig: {script['title']}",
                f"{script['caption'].strip()}\n\nGeplant für {date} (beste Uhrzeit). "
                + ("Bitte in der App freigeben." if cfg.get("require_approval") else ""),
                tags=["clapper"], click=(url.split("#")[0] + "#approvals") if url else None)
    print(f"[bot] eingeplant: {pid} am {date}")


if __name__ == "__main__":
    main()
