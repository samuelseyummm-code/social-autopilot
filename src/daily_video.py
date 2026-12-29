"""Video-Bot: erstellt jeden Tag ein neues Kurzvideo (Skript, Stimme, Untertitel, Rendern)
und plant es in posts.yaml ein – mit Caption und Hashtags. Läuft in GitHub Actions.

Thema (Nische): abwechselnd glaube / lifehack / gym. Sobald genug Zahlen da sind,
kommt die Nische, die bei deinen Zuschauern am besten läuft, öfter dran.
"""
from __future__ import annotations

import json
import re
import os
import random
import shutil
import subprocess
import sys
from collections import Counter
from datetime import timedelta

import learn
import notify
from common import POSTS_FILE, ROOT, config, load_yaml, now

GEN = ROOT / "generator"
ALL_NICHES = ["glaube", "lifehack", "gym"]
# Fokus (28.12.): nur noch Gym – klares Profil. Über die Variable NICHES wieder erweiterbar.
NICHES = [n for n in os.environ.get("NICHES", "gym").split(",") if n in ALL_NICHES] or ["gym"]
DAYS_AHEAD = 1    # plant heute + morgen
MAX_PER_RUN = 6   # höchstens so viele Videos pro Lauf (Stimmen-Tageslimit, Laufzeit)


def clean_hashtags(raw: list) -> list[str]:
    """Hashtags säubern: zusammengeklebte trennen, Leerzeichen/Sonderzeichen raus, Doppelte raus, max. 6."""
    out: list[str] = []
    for item in raw:
        for t in re.findall(r"[\wäöüÄÖÜß]+", str(item)):
            tag = "#" + t.lower()
            if 3 <= len(tag) <= 30 and tag not in out and re.fullmatch(r"#[a-z0-9_äöüß]+", tag):  # keine fremden Schriften
                out.append(tag)
    return out[:6]


def free_slots(posts: list) -> list[str]:
    """Alle freien Post-Zeiten ab jetzt bis morgen Abend, z. B. "2026-12-09 12:00"."""
    import post_due
    taken = {post_due.due_time(p).strftime("%Y-%m-%d %H:%M") for p in posts if not p.get("skip")}
    slots = config().get("slots", ["18:00"])
    limit = int(config().get("max_per_day") or len(slots))
    # Alle Videos des Tages zählen, nicht nur gleiche Uhrzeiten: nach der Umstellung von 5 auf 3 Zeiten
    # kamen am 22.12. sonst 7 Videos zusammen (5 alte + 2 neue Uhrzeiten).
    per_day = Counter(w[:10] for w in taken)
    current = now()
    out = []
    for i in range(DAYS_AHEAD + 1):
        d = (current.date() + timedelta(days=i)).isoformat()
        for t in slots:
            when = f"{d} {t}"
            if per_day[d] < limit and when not in taken and when > current.strftime("%Y-%m-%d %H:%M"):
                out.append(when)
                per_day[d] += 1
    return out


def pick_niche(posts: list) -> str:
    forced = os.environ.get("NICHE", "").strip()
    if forced in ALL_NICHES:
        return forced
    if len(NICHES) == 1:
        return NICHES[0]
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


def make_one(posts: list, when: str) -> bool:
    niche = pick_niche(posts)
    hints = learn.hints_for(niche)
    if niche == "gym" and not os.environ.get("TOPIC"):
        import ideen
        hints = " ".join(x for x in (hints, ideen.hinweise()) if x)
    print(f"[bot] Neues {niche}-Video für {when}" + (f" | Hinweise: {hints[:200]}" if hints else ""), flush=True)

    out = ROOT / "tmp" / "gen"
    out.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "GEN_OUT": str(out), "GEN_HISTORY": str(GEN / "history.json")}
    cmd = [sys.executable, str(GEN / "make_video.py"), niche] + (["--hints", hints] if hints else [])
    if os.environ.get("TOPIC"):
        cmd += ["--topic", os.environ["TOPIC"]]
    res = subprocess.run(cmd, env=env, stdout=subprocess.PIPE, text=True)
    if res.returncode != 0:
        return False
    video = res.stdout.strip().splitlines()[-1]
    job = os.path.dirname(video)
    script = json.load(open(os.path.join(job, "script.json"), encoding="utf8"))
    style = json.load(open(os.path.join(job, "timeline.json"), encoding="utf8")).get("style", "")

    pid = os.path.basename(job).split("_", 3)[-1]  # <slug> ohne Datum/Nische
    if any(p["id"] == pid for p in posts):
        pid = f"{pid}-{now():%m%d%H%M}"
    dest = ROOT / "videos" / f"{pid}.mp4"
    dest.parent.mkdir(exist_ok=True)
    shutil.copy(video, dest)

    tags = clean_hashtags(script.get("hashtags", [])) + ["auto"]
    cfg = config()
    plats = [p for p in ("youtube", "tiktok") if cfg["platforms"].get(p, {}).get("enabled")
             and (not cfg["platforms"][p].get("slots") or when[-5:] in cfg["platforms"][p]["slots"])]
    video_line = f"  video: videos/{pid}.mp4\n"
    try:
        import drive
        if drive.enabled():
            res = drive.upload(dest, f"Geplant/{niche}", f"{pid}.mp4")
            idx = drive.index()
            idx[pid] = {"id": res["id"], "url": res.get("webViewLink"), "status": "geplant",
                        "folder": f"Geplant/{niche}"}
            drive.save_index(idx)
            video_line = f"  drive_id: {res['id']}\n"
            dest.unlink()
            print(f"[drive] {pid} in Drive abgelegt (Geplant/{niche})", flush=True)
    except Exception as e:  # noqa: BLE001 – dann bleibt das Video eben im Repo
        print(f"[drive] Upload fehlgeschlagen, Video bleibt im Repo: {str(e)[:150]}", flush=True)
    entry = (f"\n- id: {pid}\n{video_line}  niche: {niche}\n  style: {style or 'emoji'}\n"
             f"  title: {yaml_q(script['title'])}\n  description: {yaml_q(script['caption'].strip())}\n"
             f"  hashtags: {json.dumps(tags, ensure_ascii=False)}\n  platforms: [{', '.join(plats)}]\n"
             f"  publish_at: \"{when}\"\n  approved: {'false' if cfg.get('require_approval') else 'true'}\n")
    POSTS_FILE.write_text(POSTS_FILE.read_text(encoding="utf8").rstrip() + "\n" + entry, encoding="utf8")
    posts[:] = load_yaml(POSTS_FILE)  # prüft, dass die Datei gültig bleibt
    print(f"[bot] eingeplant: {pid} am {when}", flush=True)
    return True


def save_progress(when: str) -> None:
    """In der Cloud nach jedem Video sofort speichern, damit nichts verloren geht."""
    if not os.environ.get("GITHUB_ACTIONS"):
        return
    import subprocess
    sh = lambda *a: subprocess.run(list(a), check=False)
    sh("git", "config", "user.name", "social-autopilot")
    sh("git", "config", "user.email", "actions@users.noreply.github.com")
    sh("git", "add", "-A", "videos", "posts.yaml", "generator/history.json", "data")
    if subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode == 0:
        return
    sh("git", "commit", "-m", f"Video-Bot: Video für {when} eingeplant")
    for _ in range(3):
        if subprocess.run(["git", "pull", "--rebase", "-q"]).returncode == 0 and \
           subprocess.run(["git", "push", "-q"]).returncode == 0:
            return


def main() -> None:
    import time
    start = time.time()
    budget = float(os.environ.get("TIME_BUDGET_MIN") or 80) * 60
    posts = load_yaml(POSTS_FILE, []) or []
    if os.environ.get("TARGET_DATE"):
        slots = [os.environ["TARGET_DATE"]]
    else:
        slots = free_slots(posts)[:int(os.environ.get("MAX_VIDEOS") or MAX_PER_RUN)]
    if not slots:
        print("[bot] Alle Post-Zeiten bis morgen sind schon belegt.")
        return
    made, failed = [], 0
    for when in slots:
        if time.time() - start > budget:
            print("[bot] Zeit für diesen Lauf aufgebraucht – Rest beim nächsten Lauf.")
            break
        if make_one(posts, when):
            made.append(when)
            save_progress(when)
        else:
            failed += 1
            if failed >= 3:  # z. B. Tageslimit der Stimme erreicht -> später weiter
                break
    url = notify.dashboard_url()
    if made:
        notify.send(f"🎬 {len(made)} neue Videos eingeplant",
                    "Geplant für: " + ", ".join(m[5:].replace("-", ".", 1) for m in made) +
                    (f"\n{len(slots) - len(made)} Zeit(en) noch frei – nächster Versuch beim nächsten Lauf." if len(made) < len(slots) else ""),
                    tags=["clapper"], click=(url.split("#")[0] + "#plan") if url else None)
    if not made:
        notify.send("⚠️ Video-Bot: diesmal kein Video",
                    "Beim Erstellen ist etwas schiefgegangen (z. B. Tageslimit der Stimme). "
                    "Ich versuche es beim nächsten Lauf wieder.", tags=["warning"])
        raise SystemExit(1)


if __name__ == "__main__":
    main()
