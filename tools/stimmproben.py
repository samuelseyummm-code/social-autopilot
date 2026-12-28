"""Hörproben: derselbe Gym-Text mit mehreren Männerstimmen (wird nicht gepostet)."""
import os, subprocess, sys, wave
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'generator'))
import gemini_tts, make_video as m
TEXT = ('Dein Seitheben bringt dir gar nichts. Du schwingst die Hanteln hoch wie ein Vogel kurz vorm Absturz, '
        'und deine Schulter? Die macht Pause! Nimm weniger Gewicht, Ellenbogen leicht gebeugt, und heb nur bis auf Schulterhöhe. '
        'Zwei Sekunden runter. Spürst du das? Genau da wächst sie.')
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
ok = 0
for v in sys.argv[2:]:
    try:
        pcm = gemini_tts.tts_any(TEXT, v, m.NICHES['gym']['style'])
    except (Exception, SystemExit) as e:
        print(v, 'FEHLER', type(e).__name__, str(e)[:200]); continue
    wav = f'{out}/{v}.wav'
    with wave.open(wav, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(pcm)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', wav, '-b:a', '160k', f'{out}/{v}.mp3'], check=True)
    os.remove(wav); ok += 1
    print(v, f'{len(pcm)/48000:.1f}s', f'{len(TEXT.split())/(len(pcm)/48000):.2f} Wörter/s')
sys.exit(0 if ok else 1)
