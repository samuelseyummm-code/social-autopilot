# Musik – Quellen und Lizenzen

## Pixabay (vom Nutzer ausgesucht, nur verschlüsselt im Repo, siehe src/musik_tresor.py)
Lizenz: Pixabay Content License (kostenlos, auch monetarisiert, keine Namensnennung nötig, keine offene Weitergabe der Datei).

| Bereich | Titel | Künstler | Länge | Geprüft | Link |
|---|---|---|---|---|---|
| gym | Banger Trap Beat - Trap Music | SolarFLEX | 1:21 | 29.12.2026: nicht "Content ID Registered", nicht KI-generiert | https://pixabay.com/music/trap-banger-trap-beat-trap-music-639961/ |

Nur Tracks ohne "Content ID Registered" nehmen (diese Markierung hatten "Up From Ash" und "Phonk", die Sperren vom Dezember). Die Markierung kann sich ändern.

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
