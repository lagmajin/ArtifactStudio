"""Phase385: the single group and the parallel reduction of the exposure sums.

It builds the synthetic chart at 4K and 8K, runs the probe, and reports the
gain of both reductions and the timing of each stage.
"""
import json
import os
import re
import subprocess
from pathlib import Path

import numpy as np

root = Path(__file__).resolve().parents[3]
out = root / 'output/ImageAlgebraLab/phase385_388'
out.mkdir(parents=True, exist_ok=True)
os.chdir(out)
os.environ['PATH'] = str(root / 'out/build/x64-Debug-Agent-Clang24SLOC/WinPixEventRuntime/bin/x64') + \
    ';' + os.environ['VULKAN_SDK'] + '/Bin;' + os.environ['PATH']

MODES = [301, 305]
SIZES = [(3840, 2160), (7680, 4320)]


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


def main():
    results = {}
    for w, h in SIZES:
        raw = out / f'chart-{w}x{h}.rgba32f'
        if not raw.exists():
            chart(w, h).astype(np.float32).tofile(raw)
        for mode in MODES:
            key = f'{w}x{h}-{mode}'
            log = out / f'{key}.log'
            with log.open('wb') as f:
                r = subprocess.run([str(out / 'probe.exe'), str(w), str(h), str(mode), str(raw)], stdout=f)
            if r.returncode:
                raise SystemExit(f'{key} failed with {r.returncode}')
            text = re.sub(r'\x1b\[[0-9;]*m', '', log.read_text(errors='replace'))
            single = parallel = None
            times = {}
            for line in text.splitlines():
                if line.startswith('gain single'):
                    single = [float(v) for v in line.split()[2:6]]
                elif line.startswith('gain parallel'):
                    parallel = [float(v) for v in line.split()[2:6]]
                elif line.startswith('frames '):
                    parts = line.split()
                    times = dict(single=float(parts[3]), slice=float(parts[5]), final=float(parts[7]))
            if single is None or parallel is None:
                raise SystemExit(f'{key}: no gain line')
            results[key] = dict(size=[w, h], mode=mode, gain_single=single, gain_parallel=parallel,
                                gain_diff=max(abs(a - b) for a, b in zip(single, parallel)), times=times)
            print(f'{key:18} single {single[0]:.9f} parallel {parallel[0]:.9f} '
                  f'diff {results[key]["gain_diff"]:.2e} single {times["single"]:.4f} '
                  f'slice {times["slice"]:.4f} final {times["final"]:.4f}', flush=True)
    (out / 'results.json').write_text(json.dumps(results, indent=2) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
