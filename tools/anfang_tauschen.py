"""Ersetzt in einem geplanten Video nur die ersten Sekunden durch tools/clips/<id>.mp4 (Ton bleibt gleich) und gibt es wieder frei."""
import os, subprocess, sys
from pathlib import Path
import yaml
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
import drive
pid, bis = os.environ['ID'], float(os.environ['BIS'])
text = (ROOT / 'posts.yaml').read_text(encoding='utf8')
p = next(x for x in yaml.safe_load(text) if x['id'] == pid)
src, out = Path('/tmp/alt.mp4'), Path('/tmp/neu.mp4')
drive.download(p['drive_id'], src)
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(src), '-i', str(ROOT / 'tools/clips' / f'{pid}.mp4'), '-filter_complex',
                f"[0:v][1:v]overlay=enable='lt(t,{bis})':eof_action=pass,format=yuv420p[v]", '-map', '[v]', '-map', '0:a',
                '-c:v', 'libx264', '-crf', '18', '-preset', 'slow', '-c:a', 'copy', '-movflags', '+faststart', str(out)], check=True)
print(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration:stream=width,height,r_frame_rate', '-of', 'csv', str(out)], capture_output=True, text=True).stdout)
res = drive.upload(out, f"Geplant/{p['niche']}", f'{pid}.mp4')
idx = drive.index(); idx[pid] = {**idx.get(pid, {}), 'id': res['id'], 'url': res.get('webViewLink')}; drive.save_index(idx)
i = text.index(f'- id: {pid}\n')
block = text[i:].replace(f"drive_id: {p['drive_id']}", f"drive_id: {res['id']}", 1).replace('  skip: true\n', '', 1)
(ROOT / 'posts.yaml').write_text(text[:i] + block, encoding='utf8')
print('FERTIG', pid)
