"""Phase389: the five exposure modes over semi transparent and HDR material.

Three materials are built at 4K from the synthetic chart of phase365_368:
  alphaHole  the upper left quadrant is fully transparent
  alphaRamp  alpha runs from 0 to 1 along x
  hdr        a small region is eight times brighter, above the display range
"""
import json
import os
import re
import subprocess
from pathlib import Path

import numpy as np

root = Path(__file__).resolve().parents[3]
out = root / 'output/ImageAlgebraLab/phase389_392'
out.mkdir(parents=True, exist_ok=True)
os.chdir(out)
os.environ['PATH'] = str(root / 'out/build/x64-Debug-Agent-Clang24SLOC/WinPixEventRuntime/bin/x64') + \
    ';' + os.environ['VULKAN_SDK'] + '/Bin;' + os.environ['PATH']

W, H = 3840, 2160
MODES = [301, 302, 303, 304, 305]


def chart():
    x = np.arange(W)[None, :]
    y = np.arange(H)[:, None]
    a = np.where((x + y) % 79 < 5, 0.0,
                 np.where((x // 9 + y // 11) % 7 == 0, 0.5,
                          np.where(x % 128 < 8, 0.713, 1.0)))
    r = np.where(x % 128 < 8, 63.73, (x % 97) / 96.0 - 0.25) * a
    g = ((x + y) % 31) / 30.0 * a
    b = np.where(x % 113 == y % 113, 0.91, 0.18) * a
    return np.stack([r, g, b, np.ones_like(a)], axis=-1)


def materials():
    base = chart()
    hole = base.copy()
    hole[:H // 2, :W // 2, 3] = 0.0
    ramp = base.copy()
    ramp[..., 3] = np.repeat((np.arange(W) / (W - 1))[None, :], H, axis=0)
    hdr = base.copy()
    hdr[H // 3:H // 3 + 240, W // 3:W // 3 + 240, :3] *= 8.0
    out_mats = {}
    for name, img in (('alphaHole', hole), ('alphaRamp', ramp), ('hdr', hdr)):
        path = out / f'{name}.rgba32f'
        img.astype(np.float32).tofile(path)
        out_mats[name] = str(path)
        alpha = img[..., 3]
        print(f'{name}: alpha min {alpha.min():.3f} max {alpha.max():.3f} '
              f'opaque share {(alpha > 0.99).mean():.4f} rgb max {img[..., :3].max():.3f}', flush=True)
    return out_mats


def main():
    mats = materials()
    results = {}
    for name, path in mats.items():
        for mode in MODES:
            key = f'{name}-{mode}'
            log = out / f'{key}.log'
            with log.open('wb') as f:
                r = subprocess.run([str(out / 'probe.exe'), str(W), str(H), str(mode), path, '10'], stdout=f)
            if r.returncode:
                raise SystemExit(f'{key} failed with {r.returncode}')
            text = re.sub(r'\x1b\[[0-9;]*m', '', log.read_text(errors='replace'))
            gain = None
            for line in text.splitlines():
                if line.startswith('gain gpu'):
                    gain = [float(v) for v in line.split()[2:6]]
            if gain is None:
                raise SystemExit(f'{key}: no gain line')
            results[key] = dict(material=name, mode=mode, gain=gain, size=[W, H])
            print(f'{key:20} gain {gain[0]:.6f} {gain[1]:.6f} {gain[2]:.6f}', flush=True)
    (out / 'results.json').write_text(json.dumps(results, indent=2) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
