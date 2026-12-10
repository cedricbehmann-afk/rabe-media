#!/usr/bin/env python3
"""Monte une story live action (1080x1920) depuis des rushes de rabe-media.
Usage : python3 outils/montage_story.py spec.json
spec.json : {"id": "...", "clips":[{"file":"rushes/2026-11-08/IMG_4639.mp4","ss":5,"t":4.5}, ...],
 "cards":[{"lines":["QUIZ :","..."],"sizes":[84,84],"colors":["#FFFFFF","#FFC857"],"y":330,"start":0.3,"end":4.2}],
 "footer":["Tout est sur","assistant-rabe.com"], "music":"sons/xxx.mp3" (facultatif), "out":"stories/<id>.mp4"}
Contrôles intégrés : une ligne trop large fait échouer la carte ; texte hors zones sûres (y<250 ou fond>1540) refusé.
Génère aussi <out>.planche.png (1 image / 1,6 s) et <out>.f1/f2/f3.png (début, milieu, fin) à REGARDER avec Read."""
import json, os, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFont
W, H = 1080, 1920
FONT = '/usr/share/fonts/opentype/inter/InterDisplay-Bold.otf'
FADE = 0.5
def card(path, lines, sizes, colors, y, box=True):
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    fonts = [ImageFont.truetype(FONT, s) for s in sizes]
    bb = [d.textbbox((0, 0), t, font=f) for t, f in zip(lines, fonts)]
    tot = sum(b[3]-b[1] for b in bb) + 30*(len(lines)-1)
    wmax = max(b[2]-b[0] for b in bb)
    assert wmax <= W-220, ("ligne trop large", lines, wmax)
    x0 = (W-wmax)//2-50; y0 = y-40; y1 = y0+tot+80
    assert y0 >= 250 and y1 <= 1540, ("hors zone sûre", lines, y0, y1)
    if box: d.rounded_rectangle((x0, y0, x0+wmax+100, y1), 40, fill=(0, 0, 0, 150))
    cy = y
    for t, f, c, b in zip(lines, fonts, colors, bb):
        d.text(((W-(b[2]-b[0]))//2-b[0], cy-b[1]), t, font=f, fill=c); cy += b[3]-b[1]+30
    im.save(path)
def main(spec_path):
    s = json.load(open(spec_path)); tmp = tempfile.mkdtemp()
    clips, cards = s['clips'], s['cards']
    inputs, fc, labels, dur = [], [], [], []
    for i, c in enumerate(clips):
        inputs += ['-ss', str(c['ss']), '-t', str(c['t']), '-i', c['file']]
        z = f"zoompan=z='1.0+0.05*on/(30*{c['t']})':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps=30"
        fc.append(f"[{i}:v]setpts=PTS-STARTPTS,{z},format=yuv420p[c{i}]"); dur.append(c['t'])
    cur, off, total = 'c0', 0.0, clips[0]['t']
    for i in range(1, len(clips)):
        off = total - FADE; nxt = f"x{i}"
        fc.append(f"[{cur}][c{i}]xfade=transition=fade:duration={FADE}:offset={off}[{nxt}]")
        cur = nxt; total = off + clips[i]['t']
    n = len(clips)
    allcards = list(cards)
    if s.get('footer'):
        allcards.append({"lines": s['footer'], "sizes": [56, 56], "colors": ["#FFFFFF", "#FFC857"], "y": 1130, "start": 0.3, "end": total})
    for j, c in enumerate(allcards):
        p = os.path.join(tmp, f"k{j}.png"); card(p, c['lines'], c['sizes'], c['colors'], c['y'])
        inputs += ['-i', p]
        nxt = f"o{j}"
        fc.append(f"[{cur}][{n+j}:v]overlay=0:0:enable='between(t,{c['start']},{c['end']})'[{nxt}]"); cur = nxt
    out = s['out']; os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
    cmd = ['ffmpeg', '-v', 'error', '-y'] + inputs
    if s.get('music'):
        cmd += ['-stream_loop', '-1', '-i', s['music']]
        fc_s = ';'.join(fc)
        cmd += ['-filter_complex', fc_s, '-map', f'[{cur}]', '-map', f'{n+len(allcards)}:a', '-c:a', 'aac', '-b:a', '160k',
                '-af', f'afade=t=out:st={total-0.8}:d=0.8', '-t', str(total)]
    else:
        cmd += ['-filter_complex', ';'.join(fc), '-map', f'[{cur}]', '-an']
    cmd += ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out]
    subprocess.run(cmd, check=True, timeout=300)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', out, '-vf', 'fps=1/1.6,scale=270:-1,tile=8x1', '-frames:v', '1', out+'.planche.png'], check=True)
    for k, t in zip(('f1', 'f2', 'f3'), (0.8, total/2, total-1)):
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(t), '-i', out, '-frames:v', '1', f'{out}.{k}.png'], check=True)
    print('OK', out, round(total, 1), 's')
main(sys.argv[1])
