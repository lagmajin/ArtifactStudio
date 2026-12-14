"""Phase177 runner: measures the second stage with different output tile shapes."""
import os
import re
import subprocess
import json
import numpy as np
from pathlib import Path

root = Path(__file__).resolve().parents[3]
out = root / 'output/ImageAlgebraLab/phase177'
out.mkdir(parents=True, exist_ok=True)
os.chdir(out)
os.environ['PATH'] = str(root / 'out/build/x64-Debug-Agent-Clang24SLOC/WinPixEventRuntime/bin/x64') + \
    ';' + os.environ['VULKAN_SDK'] + '/Bin;' + os.environ['PATH']

results = {}
summary = out / 'summary.json'
if summary.exists():
    results = json.loads(summary.read_text(encoding='utf-8'))

# mode 0 is the full update with the inherited 16x16 second stage,
# mode 6 uses a 32x8 tile, mode 7 uses a 32x16 tile with the reduced shared memory.
MODES = '0,6,7'
plan = [(3840, 2160, [0, 1, 2, 4], 20), (7680, 4320, [0, 1], 10)]
for w, h, cases, frames in plan:
    for case in cases:
        key = f'{w}-{case}'
        if key in results:
            print('skip', key, flush=True)
            continue
        log = Path(key + '.log')
        with log.open('wb') as f:
            r = subprocess.run([str(out / 'probe.exe'), str(w), str(h), str(frames), str(case), MODES],
                               stdout=f)
        text = re.sub(r'\x1b\[[0-9;]*m', '', log.read_text(errors='replace'))
        if r.returncode:
            raise SystemExit(f'{key} failed with {r.returncode}')
        lines = [s.split()[1:] for s in text.splitlines() if s.startswith('frame ')]
        values = np.array([s[2:] for s in lines], float)
        assert values.shape == (2 * frames, 16), values.shape
        result = dict(modes=MODES, frames=2 * frames)
        result['p50_p95'] = np.percentile(values, [50, 95], axis=0).round(6).tolist()
        results[key] = result
        print(key, json.dumps(result['p50_p95'][0]), flush=True)
        summary.write_text(json.dumps(results, indent=2) + '\n', newline='\n')
