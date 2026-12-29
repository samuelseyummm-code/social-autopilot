"""Eingeplante Videos zum Prüfen bereitlegen: python tools/pruefen.py id1,id2 (leer = alle ab jetzt eingeplanten)
-> pruefung/<id>.mp4 (klein) und pruefung/<id>.txt (gesprochener Text mit Zeiten). Ändert und postet nichts."""
import datetime, os, subprocess, sys
from pathlib import Path
import yaml
os.environ.setdefault('GEMINI_API_KEY', 'nicht-gebraucht')
W = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(W), str(W / 'src'), str(W / 'generator')]
import drive
import make_video

ids = [x for x in (sys.argv[1] if len(sys.argv) > 1 else '').split(',') if x]
jetzt = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=1)).strftime('%Y-%m-%d %H:%M')
Path('pruefung').mkdir(exist_ok=True)
for p in yaml.safe_load((W / 'posts.yaml').read_text()):
    if not p.get('drive_id') or (p['id'] not in ids if ids else str(p.get('publish_at')) < jetzt):
        continue
    src = drive.download(p['drive_id'], Path('gross.mp4'))
    ziel = f"pruefung/{p['id']}"
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(src), '-vf', 'scale=540:-2', '-crf', '27', '-c:a', 'aac', '-b:a', '96k', ziel + '.mp4'], check=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(src), '-ac', '1', '-ar', '16000', 'p.wav'], check=True)
    ws, zeilen, satz = make_video.transcribe('p.wav'), [], []
    for a, b, w in ws:
        satz.append((a, w))
        if w[-1] in '.!?:':
            zeilen.append(f"{satz[0][0]:5.1f}  {' '.join(x[1] for x in satz)}"); satz = []
    if satz:
        zeilen.append(f"{satz[0][0]:5.1f}  {' '.join(x[1] for x in satz)}")
    Path(ziel + '.txt').write_text(f"{p['title']} · {p['publish_at']}\n" + '\n'.join(zeilen))
    print('bereit:', p['id'])
