"""Wochenbericht: Claude analysiert, was gut und was schlecht läuft."""
from __future__ import annotations

import json
import os

import build_dashboard
import learn
import notify
from common import config, now, save_json

SYSTEM = (
    "Du bist ein erfahrener Social-Media-Analyst. Du bekommst die Zahlen eines Creators "
    "für YouTube, TikTok und Instagram als JSON. Schreibe auf Deutsch, in einfacher Sprache, "
    "einen kurzen Wochenbericht in Markdown mit genau diesen Abschnitten:\n"
    "## Kurz gesagt (2 Sätze)\n## Was gut läuft\n## Was schlecht läuft\n"
    "## 3 konkrete Tipps für nächste Woche\n## Was ich mir merke\n"
    "Im letzten Abschnitt 2–5 kurze Stichpunkte (je eine Zeile, beginnend mit '- '): "
    "dauerhafte Erkenntnisse, was bei diesem Creator funktioniert und was nicht. "
    "Du bekommst unter 'bisher_gelernt' deine früheren Erkenntnisse: prüfe sie mit den neuen "
    "Zahlen, bestätige oder korrigiere sie, und wiederhole nichts wörtlich. "
    "Unter 'auswertung' steht, welche Uhrzeiten, Wochentage und Hashtags im Vergleich zum "
    "Median (score 1.0 = Durchschnitt) am besten laufen, und welche Videos Hits und Flops waren.\n"
    "Nenne Videos beim Titel und belege jede Aussage mit Zahlen aus den Daten. "
    "Erfinde keine Zahlen. Wenn es noch zu wenig Daten gibt, sag das ehrlich."
)


def summary_for_model(data: dict) -> dict:
    return {
        "plattformen": data["platforms"],
        "aufrufe_pro_tag_letzte_14_tage": data["daily"][-14:],
        "top_videos": data["videos"][:10],
        "schwaechste_videos": data["videos"][-5:] if len(data["videos"]) > 10 else [],
        "aufrufe_nach_posting_stunde": data["hours"],
        "auswertung": (data.get("insights") or {}).get("platforms", {}),
        "bisher_gelernt": (data.get("insights") or {}).get("learnings", []),
    }


def learned_points(text: str) -> list[str]:
    if "## Was ich mir merke" not in text:
        return []
    part = text.split("## Was ich mir merke", 1)[1].split("\n## ", 1)[0]
    return [l.strip()[2:].strip() for l in part.splitlines() if l.strip().startswith("- ")][:5]


def ask_claude(payload: dict) -> str:
    import anthropic

    client = anthropic.Anthropic()
    resp = client.beta.messages.create(
        model=config().get("report", {}).get("model", "claude-opus-5-5"),
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": "medium"},
        system=SYSTEM,
        messages=[{"role": "user", "content": json.dumps(payload, ensure_ascii=False)}],
    )
    if resp.stop_reason == "refusal":
        raise RuntimeError("Claude hat den Bericht abgelehnt")
    return "".join(b.text for b in resp.content if b.type == "text").strip()


def fallback_text(data: dict) -> str:
    lines = ["## Kurz gesagt", "Automatischer Bericht ohne KI (ANTHROPIC_API_KEY fehlt).", "## Zahlen"]
    for p, s in data["platforms"].items():
        lines.append(f"- **{p}**: {s['views_7d']} Aufrufe in 7 Tagen (Vorwoche {s['views_prev_7d']}), "
                     f"Follower {s['followers']}")
    if data["videos"]:
        top = data["videos"][0]
        lines.append(f"\nBestes Video: „{top['title']}“ ({top['platform']}, {top['views']} Aufrufe)")
    return "\n".join(lines)


def main() -> None:
    learn.main()
    data = build_dashboard.main()
    if os.environ.get("ANTHROPIC_API_KEY"):
        try:
            text = ask_claude(summary_for_model(data))
        except Exception as e:  # noqa: BLE001
            print(f"[bericht] Claude-Fehler: {e}")
            text = fallback_text(data)
    else:
        text = fallback_text(data)
    learn.remember(learned_points(text))
    save_json(build_dashboard.REPORT_FILE, {"generated_at": now().isoformat(timespec="minutes"), "text": text})
    build_dashboard.main()

    short = text.split("##")[1].split("\n", 1)[1].strip() if text.count("##") >= 2 else text[:200]
    notify.send("📊 Dein Wochenbericht ist da", short[:300], tags=["bar_chart"],
                click=notify.dashboard_url())


if __name__ == "__main__":
    main()
