"""Phase373: the five exposure modes on four photographic plates, on D3D12.

The plates are prepared exactly as phase301_305 does it: Pillow RGB, long edge
768 with LANCZOS, sRGB decoded to linear Rec.709, RGBA32F, premultiplied. The
raw input files and the results stay under output/.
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
lab = root / 'experiments/ImageAlgebraLab'
out = root / 'output/ImageAlgebraLab/phase373_376'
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
MODES = [301, 302, 303, 304, 305]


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
        plates.append(dict(name=stem, sha256=digest, w=w, h=h, raw=str(raw)))
        print(f'{stem} {w}x{h} {digest[:12]}', flush=True)
    return plates


def run_probe(plate, mode):
    log = out / f'{plate["name"]}-{mode}.log'
    with log.open('wb') as f:
        r = subprocess.run([str(out / 'probe.exe'), str(plate['w']), str(plate['h']), str(mode),
                            plate['raw'], '10'], stdout=f)
    if r.returncode:
        raise SystemExit(f'{plate["name"]} mode {mode} failed with {r.returncode}')
    text = re.sub(r'\x1b\[[0-9;]*m', '', log.read_text(errors='replace'))
    gain = None
    for line in text.splitlines():
        if line.startswith('gain gpu'):
            gain = [float(v) for v in line.split()[2:6]]
    if gain is None:
        raise SystemExit(f'{plate["name"]} mode {mode}: no gain line')
    times = {}
    for line in text.splitlines():
        if line.startswith('frames '):
            parts = line.split()
            times['aggregate'] = float(parts[3])
            times['apply'] = float(parts[5])
    return gain, times


def main():
    plates = prepare()
    results = {}
    for plate in plates:
        for mode in MODES:
            gain, times = run_probe(plate, mode)
            graded = out / 'graded.bin'
            # keep the graded surface per plate and mode for the offline check
            dest = out / f'{plate["name"]}-{mode}.bin'
            dest.write_bytes(graded.read_bytes())
            results[f'{plate["name"]}-{mode}'] = dict(gain=gain, times=times, size=[plate['w'], plate['h']])
            print(f'{plate["name"]} {mode} gain {gain} {times}', flush=True)
    (out / 'results.json').write_text(json.dumps(results, indent=2) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
