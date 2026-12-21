"""Tauscht in schon fertigen, noch nicht veröffentlichten Videos die Musik aus.
Stimme wird mit Demucs von der alten Musik getrennt, neue eigene Musik darunter gelegt, Bild bleibt gleich."""
import json, os, re, subprocess, sys
from pathlib import Path
import yaml
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
ROOT = Path(__file__).resolve().parents[1]
MUSIC = ROOT / 'generator' / 'music'
IDS = [x for x in os.environ.get('IDS', '').split(',') if x]
TR = json.loads((MUSIC / 'tracks.json').read_text())

def pick(niche, title):
    t = title.lower()
    if niche == 'lifehack' and re.search(r'küche|kleid|schrank|haushalt|putz|wasch|koch|ordnung', t):
        key = 'locker'
    elif niche == 'gym' and re.search(r'motivation|disziplin|mindset|wahrheit|ausrede', t):
        key = 'oldschool'
    else:
        key = None
    lst = TR[niche]
    return next((x['file'] for x in lst if x['key'] == key), next(x['file'] for x in lst if x.get('default')))

def run(*a):
    subprocess.run(a, check=True)

text = (ROOT / 'posts.yaml').read_text()
posts = yaml.safe_load(text); posts = posts.get('posts', posts) if isinstance(posts, dict) else posts
work = Path('/tmp/swap'); work.mkdir(exist_ok=True)
import drive
done = []
for p in posts:
    if p['id'] not in IDS:
        continue
    pid = p['id']; src = work / f'{pid}.mp4'
    if p.get('drive_id'):
        drive.download(p['drive_id'], src)
    else:
        src.write_bytes((ROOT / p['video']).read_bytes())
    wav = work / f'{pid}.wav'
    run('ffmpeg', '-v', 'error', '-y', '-i', str(src), '-vn', '-ac', '2', '-ar', '44100', str(wav))
    run(sys.executable, '-m', 'demucs', '--two-stems=vocals', '-n', 'htdemucs', '-o', str(work / 'sep'), str(wav))
    voc = work / 'sep' / 'htdemucs' / pid / 'vocals.wav'
    dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(src)],
                               capture_output=True, text=True).stdout)
    track = MUSIC / p['niche'] / pick(p['niche'], p['title'])
    out = work / f'{pid}_neu.mp4'
    # Musik: gleiche Lautstärke wie im Generator (RMS ~0.16, dann 0.15), Stimme wie bisher komprimiert, Gesamt -14 LUFS
    run('ffmpeg', '-v', 'error', '-y', '-i', str(src), '-i', str(voc), '-stream_loop', '-1', '-i', str(track),
        '-filter_complex',
        f'[1:a]aformat=channel_layouts=stereo,highpass=f=70,acompressor=threshold=0.1:ratio=3:attack=5:release=120,volume=1.5[v];'
        f'[2:a]aformat=channel_layouts=stereo,atrim=0:{dur:.2f},loudnorm=I=-22:TP=-3,volume=0.55,afade=t=out:st={max(0, dur - 1.2):.2f}:d=1.2[m];'
        f'[v][m]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=7[a]',
        '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', str(out))
    if p.get('drive_id'):
        res = drive.upload(out, f"Geplant/{p['niche']}", f'{pid}.mp4')
        text = text.replace(f"drive_id: {p['drive_id']}", f"drive_id: {res['id']}", 1)
    else:
        (ROOT / p['video']).write_bytes(out.read_bytes())
    print(f'[musik] {pid}: neue Musik {track.name}', flush=True)
    done.append(pid)
(ROOT / 'posts.yaml').write_text(text)
print('FERTIG:', ','.join(done))
