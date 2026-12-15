"""Phase187: the cost of adding a fourth stage (a per channel affine grade)."""
import os
import re
import subprocess
import json
import numpy as np
from pathlib import Path

root = Path(__file__).resolve().parents[3]
out = root / 'output/ImageAlgebraLab/phase187'
out.mkdir(parents=True, exist_ok=True)
os.chdir(out)
os.environ['PATH'] = str(root / 'out/build/x64-Debug-Agent-Clang24SLOC/WinPixEventRuntime/bin/x64') + \
    ';' + os.environ['VULKAN_SDK'] + '/Bin;' + os.environ['PATH']

results = {}
summary = out / 'summary.json'
if summary.exists():
    results = json.loads(summary.read_text(encoding='utf-8'))

# mode 0 is the three stage pipeline, mode 9 the same with the grade folded into
# the last stage, mode 8 the same with the grade as an extra stage of its own.
MODES = '0,8,9'
NMODES = 11
plan = [(3840, 2160, [0], 20), (7680, 4320, [0], 10)]
for w, h, cases, frames in plan:
    for case in cases:
        key = f'{w}-{case}'
        if key in results:
            print('skip', key, flush=True)
            continue
        log = Path(key + '.log')
        for attempt in range(3):
            with log.open('wb') as f:
                r = subprocess.run([str(out / 'probe.exe'), str(w), str(h), str(frames), str(case), MODES],
                                   stdout=f)
            if r.returncode == 0:
                break
            import time
            time.sleep(3)
        text = re.sub(r'\x1b\[[0-9;]*m', '', log.read_text(errors='replace'))
        if r.returncode:
            raise SystemExit(f'{key} failed with {r.returncode}')
        lines = [s.split()[1:] for s in text.splitlines() if s.startswith('frame ')]
        values = np.array([s[2:] for s in lines], float)
        # columns: ms[0..10] then cpu[0..10]
        result = dict(modes=MODES, frames=2 * frames, size=[w, h])
        per_mode = {}
        for mode in (0, 8, 9):
            col = values[:, mode]
            per_mode[str(mode)] = dict(
                p50=float(np.percentile(col, 50)),
                p95=float(np.percentile(col, 95)),
                min=float(col.min()))
        result['per_mode'] = per_mode
        # paired difference: mode 0 and the graded variants share the same frame
        for mode in (8, 9):
            diff = values[:, mode] - values[:, 0]
            result['per_mode'][str(mode)]['paired_diff_p50'] = float(np.percentile(diff, 50))
            result['per_mode'][str(mode)]['paired_diff_p95'] = float(np.percentile(diff, 95))
        results[key] = result
        print(key, json.dumps(per_mode), flush=True)
        summary.write_text(json.dumps(results, indent=2) + '\n', newline='\n')
