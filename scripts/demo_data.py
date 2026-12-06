"""Erzeugt Beispieldaten, um das Dashboard ohne echte Konten anzusehen.

    python scripts/demo_data.py   ->  docs/demo.json   (öffnen mit index.html?demo)
"""
import os
import random
import sys
import tempfile
from datetime import timedelta
from pathlib import Path

os.environ["SOCIAL_DATA_DIR"] = tempfile.mkdtemp()
os.environ["DASHBOARD_FILE"] = "demo.json"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import build_dashboard  # noqa: E402
from common import LOG_FILE, STATS_FILE, now, save_json  # noqa: E402

random.seed(7)
TITLES = ["Morgenroutine in 60 Sekunden", "3 Fehler beim Schneiden", "Mein Setup 2026", "So plane ich meine Woche",
          "Reaktion auf eure Kommentare", "Vorher/Nachher Edit", "5 Tipps für mehr Reichweite", "Ein Tag im Studio",
          "Die beste Kamera-Einstellung", "Q&A Teil 1"]
BASE = {"youtube": 900, "tiktok": 2600, "instagram": 1400}
HOURS = [8, 12, 17, 18, 19, 21]
today = now()
log, videos, accounts = [], [], []
for i, title in enumerate(TITLES):
    posted = (today - timedelta(days=28 - i * 3)).replace(hour=random.choice(HOURS), minute=0)
    for p in BASE:
        rid = f"{p}-{i}"
        log.append({"id": f"demo-{i:03d}", "platform": p, "title": title, "at": posted.isoformat(),
                    "status": "ok", "remote_id": rid, "url": None})
        quality = random.lognormvariate(0, 0.6) * (1.6 if posted.hour in (17, 18, 19) else 1)
        total, day = 0, posted.date()
        while day <= today.date():
            age = (day - posted.date()).days
            total += int(BASE[p] * quality * (0.55 ** age) * random.uniform(0.8, 1.2))
            videos.append({"date": day.isoformat(), "platform": p, "remote_id": rid, "views": total,
                           "likes": int(total * 0.06), "comments": int(total * 0.008), "shares": int(total * 0.004)})
            day += timedelta(days=1)
for p, start in {"youtube": 1200, "tiktok": 4800, "instagram": 2100}.items():
    f = start
    for d in range(30, -1, -1):
        f += random.randint(5, 60)
        accounts.append({"date": (today.date() - timedelta(days=d)).isoformat(), "platform": p, "followers": f})
log.append({"id": "demo-010", "platform": "tiktok", "title": "Q&A Teil 2", "at": today.isoformat(),
            "status": "error", "error": "Beispiel: TikTok-App noch nicht freigegeben (Audit läuft)"})
save_json(LOG_FILE, log)
save_json(STATS_FILE, {"videos": videos, "accounts": accounts})
save_json(build_dashboard.REPORT_FILE, {"generated_at": today.isoformat(), "text": """## Kurz gesagt
Beispielbericht mit Demo-Daten. TikTok bringt die meisten Aufrufe, Posts zwischen 17 und 19 Uhr laufen deutlich besser.
## Was gut läuft
- **TikTok** liefert die meisten Aufrufe pro Video.
- Videos, die zwischen 17 und 19 Uhr gepostet wurden, haben im Schnitt mehr Aufrufe.
## Was schlecht läuft
- Posts am Vormittag (8 Uhr) bleiben klar unter dem Durchschnitt.
- Ein TikTok-Upload ist fehlgeschlagen.
## 3 konkrete Tipps für nächste Woche
1. Alle Posts auf 17–19 Uhr legen.
2. Das Format vom Top-Video wiederholen.
3. Kommentare in der ersten Stunde beantworten."""})
build_dashboard.main()
print("Demo fertig: docs/demo.json")
