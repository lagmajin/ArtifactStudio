"""Phase381: the incremental update at the real frame sizes.

It builds the old and the new content of a synthetic chart at 4K and 8K, runs
the incremental update over three rectangle sizes, and records the gain and the
timing of the full aggregation, the update of the rectangle tiles and the
reduction of the whole frame.
"""
import json
import os
import re
import subprocess
from pathlib import Path

import numpy as np

root = Path(__file__).resolve().parents[3]
out = root / 'output/ImageAlgebraLab/phase381_384'
out.mkdir(parents=True, exist_ok=True)
os.chdir(out)
os.environ['PATH'] = str(root / 'out/build/x64-Debug-Agent-Clang24SLOC/WinPixEventRuntime/bin/x64') + \
    ';' + os.environ['VULKAN_SDK'] + '/Bin;' + os.environ['PATH']

MODES = [301, 305]
SIZES = [(3840, 2160), (7680, 4320)]
RECTS = [('tile16', 16, 16), ('rect64', 64, 64), ('rect256', 256, 256)]


def chart(w, h):
    x = np.arange(w)[None, :]
    y = np.arange(h)[:, None]
    a = np.where((x + y) % 79 < 5, 0.0,
                 np.where((x // 9 + y // 11) % 7 == 0, 0.5,
                          np.where(x % 128 < 8, 0.713, 1.0)))
    r = np.where(x % 128 < 8, 63.73, (x % 97) / 96.0 - 0.25) * a
    g = ((x + y) % 31) / 30.0 * a
    b = np.where(x % 113 == y % 113, 0.91, 0.18) * a
    return np.stack([r, g, b, a], axis=-1)


def prepare(w, h, rect):
    src = chart(w, h).astype(np.float32)
    old = src.copy()
    new = src.copy()
    rx0, ry0 = w // 2, h // 2
    new[ry0:ry0 + rect, rx0:rx0 + rect, :3] *= 4.0
    old_path = out / f'old-{w}x{h}.rgba32f'
    new_path = out / f'new-{w}x{h}-{rect}.rgba32f'
    old.tofile(old_path)
    new.tofile(new_path)
    return str(old_path), str(new_path), (rx0, ry0, rx0 + rect, ry0 + rect)


def main():
    results = {}
    for w, h in SIZES:
        for tag, rw, rh in RECTS:
            old_path, new_path, rect = prepare(w, h, rw)
            for mode in MODES:
                key = f'{w}x{h}-{tag}-{mode}'
                log = out / f'{key}.log'
                with log.open('wb') as f:
                    r = subprocess.run([str(out / 'probe.exe'), str(w), str(h), str(mode),
                                        old_path, new_path, str(rect[0]), str(rect[1]),
                                        str(rect[2]), str(rect[3])], stdout=f)
                if r.returncode:
                    raise SystemExit(f'{key} failed with {r.returncode}')
                text = re.sub(r'\x1b\[[0-9;]*m', '', log.read_text(errors='replace'))
                gain, times = None, {}
                for line in text.splitlines():
                    if line.startswith('gain gpu'):
                        gain = [float(v) for v in line.split()[2:6]]
                    if line.startswith('frames '):
                        parts = line.split()
                        times = dict(full=float(parts[3]), update=float(parts[5]), reduce=float(parts[7]))
                if gain is None:
                    raise SystemExit(f'{key}: no gain line')
                results[key] = dict(size=[w, h], rect=list(rect), mode=mode, gain=gain, times=times)
                print(f'{key:28} gain {gain[0]:.6f} full {times["full"]:.4f} '
                      f'update {times["update"]:.4f} reduce {times["reduce"]:.4f}', flush=True)
    (out / 'results.json').write_text(json.dumps(results, indent=2) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
