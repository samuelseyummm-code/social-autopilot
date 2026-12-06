# Social Autopilot

Postet Videos automatisch auf YouTube, TikTok und Instagram – in der Cloud (GitHub Actions),
auch wenn dein Mac aus ist. Holt täglich die Zahlen, schreibt montags einen Wochenbericht mit Claude,
zeigt alles im Dashboard und schickt Push-Nachrichten an Handy und Mac (ntfy).

## Was wann läuft
| Workflow | Wann | Was |
|---|---|---|
| Videos posten | alle 15 Min. | postet fällige Einträge aus `posts.yaml` |
| Zahlen abholen | täglich 06:00 | Aufrufe, Likes, Follower → Dashboard, 🔥-Meldung bei Hits |
| Wochenbericht | Montag 07:00 | Claude: was läuft gut/schlecht + 3 Tipps |
| Freigeben | per Knopfdruck | gibt ein Video frei und postet es sofort |

## Einrichtung (einmalig)
1. **GitHub**: privates Repo anlegen, diesen Ordner hochladen.
2. **ntfy**: App auf Handy + Mac, ein zufälliges Thema abonnieren (z. B. `autopilot-k3x9q…`).
   Secret `NTFY_TOPIC` = dieses Thema.
3. **YouTube**: Google-Cloud-Projekt → YouTube Data API v3 aktivieren → OAuth-Zustimmung („In Produktion“)
   → OAuth-Client „Desktop“ → JSON als `client_secret.json` hier ablegen → `python scripts/connect.py youtube`.
   Danach das YouTube-API-Audit beantragen (sonst bleiben Uploads privat).
4. **Instagram**: Konto auf Business/Creator umstellen → Meta-App mit „Instagram API mit Instagram-Login“
   → Redirect-URI eintragen → `python scripts/connect.py instagram`.
5. **TikTok**: developers.tiktok.com → App mit Login Kit + Content Posting API (Direct Post)
   → Redirect-URI eintragen → `python scripts/connect.py tiktok` → App zum Audit einreichen
   (bis dahin nur private Posts).
6. **Secrets hochladen**: `gh secret set -f .env` plus `NTFY_TOPIC`, `ANTHROPIC_API_KEY`
   und `GH_PAT` (Fine-grained Token mit „Secrets: write“ für dieses Repo – damit erneuerte Tokens gespeichert werden).
7. **Dashboard** (optional): Cloudflare Pages + Access (Login per E-Mail-Code).
   Secrets `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, Variable `DASHBOARD_URL`.

## Videos einplanen
Video in den Ordner `videos/` legen und in `posts.yaml` eintragen (Vorlage steht oben in der Datei).
Nur ein Datum bei `publish_at` = beste gelernte Uhrzeit; `auto` bei den Hashtags = deine stärksten Hashtags.
Mit `require_approval: true` (Standard) kommt vor jedem Post eine Freigabe-Nachricht.

## Selbst-Verbesserung
Jeden Morgen bewertet `src/learn.py` jedes Video nach 3 Tagen im Vergleich zu deinem Durchschnitt:
🔥-Nachricht bei Hits (≥2×), 📉-Nachricht mit Hinweis bei schwachen Videos (≤0,5×).
Daraus lernt es beste Uhrzeiten, Wochentage und Hashtags (`data/insights.json`, sichtbar im Dashboard).
Der Wochenbericht prüft frühere Erkenntnisse und schreibt neue auf einen Merkzettel.

## Lokal ansehen
```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/demo_data.py
python3 -m http.server 8765 --directory docs   # dann http://localhost:8765/?demo
```
