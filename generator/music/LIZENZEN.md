# Musik – Quellen und Lizenzen

## Pixabay (vom Nutzer ausgesucht, nur verschlüsselt im Repo, siehe src/musik_tresor.py)
Lizenz: Pixabay Content License (kostenlos, auch monetarisiert, keine Namensnennung nötig, keine offene Weitergabe der Datei).

| Bereich | Titel | Künstler | Länge | Geprüft | Link |
|---|---|---|---|---|---|
| gym | Banger Trap Beat - Trap Music | SolarFLEX | 1:21 | 29.12.2026: nicht "Content ID Registered", nicht KI-generiert | https://pixabay.com/music/trap-banger-trap-beat-trap-music-639961/ |
| gym | Revenant | poulj | 2:22 | 29.12.2026: nicht "Content ID Registered", nicht KI-generiert | https://pixabay.com/music/trap-revenant-469432/ |
| gym | Smoke and Mirrors | poulj | 2:02 | 29.12.2026: nicht "Content ID Registered", nicht KI-generiert | https://pixabay.com/music/dubstep-smoke-and-mirrors-626456/ |
| gym | Soul breaker | poulj | 2:13 | 29.12.2026: nicht "Content ID Registered", nicht KI-generiert | https://pixabay.com/music/trap-soul-breaker-616944/ |
| gym | Nightfall | poulj | 2:03 | 29.12.2026: nicht "Content ID Registered", nicht KI-generiert | https://pixabay.com/music/trap-nightfall-465091/ |
| gym | Enigma | poulj | 2:04 | 29.12.2026: nicht "Content ID Registered", nicht KI-generiert | https://pixabay.com/music/trap-enigma-495014/ |

Nur Tracks ohne "Content ID Registered" nehmen (diese Markierung hatten "Up From Ash" und "Phonk", die Sperren vom Dezember). Die Markierung kann sich ändern.
Die Markierung allein reicht nicht: Auch den Künstler prüfen (wie viele seiner Songs angemeldet sind, Kommentare über Ansprüche).
poulj: 92 Songs geprüft, 0 angemeldet; ein Nutzer berichtet bei "Journey Inward" (nicht benutzt) von einem Hinweis.
Gemieden: Sub_Clair, moodmode-studio (melden fast alles an), Kulakovka, prettyjohn1, BombinSound, AtlasAudio (Hinweise auf Ansprüche trotz fehlender Markierung).
SolarFLEX meldet viele Songs an (33 von 37), "Banger Trap Beat" am 29.12.2026 nicht: im Auge behalten.
Die poulj-Songs sind gekürzt (Start kurz vor dem Drop) und in der Lautstärke angeglichen.

## Selbst erzeugt (bei gym nur noch Reserve, falls der Tresor nicht lädt)
Alle Tracks dieser Tabelle sind selbst erzeugt (Skript tools/musik_erzeugen.py, 2026-12-21).
Eigene Melodien und Akkordfolgen; nur Tempo, Tonart und Stimmung sind an Vorbildern orientiert.
Sie stehen in keiner Content-ID-Datenbank, also keine Urheberrechts-Sperren.
Die alten Pixabay-Tracks wurden am 21.12. entfernt, weil sie Sperren ausgelöst haben.

| Bereich | Datei | Stil |
|---|---|---|
| gym | eigen-gym-episch-161bpm.mp3 | episch, fis-Moll, 161 BPM |
| gym | eigen-gym-oldschool-90bpm.mp3 | Oldschool-Hip-Hop (Boom-Bap), 90 BPM |
| lifehack | eigen-lifehack-dark-123bpm.mp3 | dunkler Trap/R&B-Beat, f-Moll, 123 BPM |
| lifehack | eigen-lifehack-locker-108bpm.mp3 | locker, Zupfgitarre, F-Dur, 108 BPM |
| glaube | eigen-glaube-nocturne-62bpm.mp3 | Nocturne-Stil (Klavier), b-Moll |

Neu erzeugen: python3 tools/musik_erzeugen.py gym|dark|light|nocturne
