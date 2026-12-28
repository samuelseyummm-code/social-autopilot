"""Kurze Hörproben: python tools/stimmprobe.py Fenrir,Puck  ->  proben/<Stimme>.mp3 (gleicher Sprechstil wie im Gym-Video)."""
import os, subprocess, sys, wave
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'generator'))
import gemini_tts, make_video

TEXT = ('Seitheben macht deine Schultern breit? Nicht so, wie du es machst! Du schnappst dir die schweren Hanteln, '
        'holst Schwung aus der Hüfte und reißt sie hoch. Sieht stark aus. Nur deine Schulter kriegt davon fast nichts ab. '
        'Nimm weniger Gewicht, Ellenbogen führen, langsam ablassen. Und plötzlich brennt genau das, was brennen soll.')
os.makedirs('proben', exist_ok=True)
ok = 0
for v in sys.argv[1].split(','):
    try:
        pcm = gemini_tts.tts_any(TEXT, v, os.environ.get('STIL') or make_video.NICHES['gym']['style'])
    except (Exception, SystemExit) as e:
        print(f'{v}: Fehler {type(e).__name__} {e}', file=sys.stderr); continue
    with wave.open('p.wav', 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(pcm)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', 'p.wav', '-b:a', '160k', f'proben/{v}.mp3'], check=True)
    print(f'{v}: {len(pcm)/48000:.1f}s, {len(TEXT.split())/(len(pcm)/48000):.2f} Wörter/s'); ok += 1
sys.exit(0 if ok else 1)
