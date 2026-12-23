"""Phase377: the exposure modes with the statistics taken over a rectangle.

The plates are prepared exactly as phase301_305 and phase373_376 do it: Pillow
RGB, long edge 768 with LANCZOS, sRGB decoded to linear Rec.709, RGBA32F,
premultiplied. For every plate three rectangles are chosen from the content:
the darkest 64x64 tile, the brightest 64x64 tile, and the central half.
"""
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

root = Path(__file__).resolve().parents[3]
out = root / 'output/ImageAlgebraLab/phase377_380'
out.mkdir(parents=True, exist_ok=True)
os.chdir(out)
os.environ['PATH'] = str(root / 'out/build/x64-Debug-Agent-Clang24SLOC/WinPixEventRuntime/bin/x64') + \
    ';' + os.environ['VULKAN_SDK'] + '/Bin;' + os.environ['PATH']

SOURCES = [
    'CinematicLooksLab/assets/portrait-2024-1536.jpg',
    'CinematicLooksLab/assets/forest-wild-1536.jpg',
    'GlowLab/assets/cc0-neon-streets-1536.jpg',
    'GlowLab/assets/cc0-street-light-night.jpg',
]
MODES = [301, 305]
LUMA = np.array([0.2126, 0.7152, 0.0722])


def prepare():
    plates = []
    for name in SOURCES:
        path = root / 'experiments' / name
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        manifest = path.parent / 'SOURCES.md'
        if manifest.exists() and digest not in manifest.read_text(encoding='utf8'):
            raise ValueError(f'{name}: hash not in the manifest')
        img = Image.open(path).convert('RGB')
        img.thumbnail((768, 768), Image.Resampling.LANCZOS)
        rgb = np.asarray(img, dtype=np.float64) / 255.0
        linear = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
        h, w = linear.shape[:2]
        rgba = np.concatenate([linear, np.ones((h, w, 1))], axis=-1)
        stem = Path(name).stem
        raw = out / f'{stem}.rgba32f'
        rgba.astype(np.float32).tofile(raw)
        luma = linear @ LUMA
        # the darkest and the brightest 64x64 tile, and the central half
        tiles = []
        for ty in range(h // 64):
            for tx in range(w // 64):
                block = luma[ty * 64:(ty + 1) * 64, tx * 64:(tx + 1) * 64]
                tiles.append((float(block.mean()), tx * 64, ty * 64))
        tiles.sort()
        rects = {
            'dark64': (tiles[0][1], tiles[0][2], tiles[0][1] + 64, tiles[0][2] + 64),
            'bright64': (tiles[-1][1], tiles[-1][2], tiles[-1][1] + 64, tiles[-1][2] + 64),
            'centre': (w // 4, h // 4, 3 * w // 4, 3 * h // 4),
        }
        plates.append(dict(name=stem, sha256=digest, w=w, h=h, raw=str(raw), rects=rects))
        print(f'{stem} {w}x{h} rects {rects}', flush=True)
    return plates


def run_probe(plate, mode, rect, tag):
    rx0, ry0, rx1, ry1 = rect
    log = out / f'{plate["name"]}-{mode}-{tag}.log'
    with log.open('wb') as f:
        r = subprocess.run([str(out / 'probe.exe'), str(plate['w']), str(plate['h']), str(mode),
                            plate['raw'], str(rx0), str(ry0), str(rx1), str(ry1)], stdout=f)
    if r.returncode:
        raise SystemExit(f'{plate["name"]} mode {mode} {tag} failed with {r.returncode}')
    text = re.sub(r'\x1b\[[0-9;]*m', '', log.read_text(errors='replace'))
    gain = None
    for line in text.splitlines():
        if line.startswith('gain gpu'):
            gain = [float(v) for v in line.split()[2:6]]
    if gain is None:
        raise SystemExit(f'{plate["name"]} mode {mode} {tag}: no gain line')
    return gain


def main():
    plates = prepare()
    results = {}
    for plate in plates:
        for mode in MODES:
            # the full frame reference: the whole frame is the aggregation area
            gain_full = run_probe(plate, mode, (0, 0, plate['w'], plate['h']), 'full')
            results[f'{plate["name"]}-{mode}-full'] = dict(
                gain=gain_full, rect=[0, 0, plate['w'], plate['h']], size=[plate['w'], plate['h']])
            for tag, rect in plate['rects'].items():
                gain = run_probe(plate, mode, rect, tag)
                results[f'{plate["name"]}-{mode}-{tag}'] = dict(
                    gain=gain, rect=list(rect), size=[plate['w'], plate['h']])
                print(f'{plate["name"]} {mode} {tag} gain {gain} rect {rect}', flush=True)
            print(f'{plate["name"]} {mode} full gain {gain_full}', flush=True)
    (out / 'results.json').write_text(json.dumps(results, indent=2) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
