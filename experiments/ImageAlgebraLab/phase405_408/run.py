"""phase405_408: cost of adding a saturation effect.

Saturation variant of phase397_400/run.py (hue) and phase187/run.py (grade).
The probe.cpp / frame-line / mode / dxil-name harness is unchanged from
phase187/397; only the folded and independent stage shaders now apply the
Rec.709 luma-preserving saturation y + SAT*(rgb-y).

Modes (same as phase187/397): 0 = three stage pipeline, 9 = saturation folded
into the last stage, 8 = saturation as an extra independent stage. Paired GPU
timestamp differences against mode 0 are the primary cost metric.

Only the 4K plan is run: an 8K probe run overwrites graded.bin/graded2.bin with
8K dumps (known phase187 trap), and the phase187/397 cost mechanism already
covers 8K, so the new per-pixel math is validated at 4K where the CPU bit check
is straightforward.
"""
import os
import re
import subprocess
import json
import numpy as np
from pathlib import Path

root = Path(__file__).resolve().parents[3]
out = root / 'output/ImageAlgebraLab/phase405_408'
out.mkdir(parents=True, exist_ok=True)
os.chdir(out)
os.environ['PATH'] = str(root / 'out/build/x64-Debug-Agent-Clang24SLOC/WinPixEventRuntime/bin/x64') + \
    ';' + os.environ['VULKAN_SDK'] + '/Bin;' + os.environ['PATH']

results = {}
summary = out / 'summary.json'
if summary.exists():
    results = json.loads(summary.read_text(encoding='utf-8'))

MODES = '0,8,9'
# 4K only (see docstring). (w, h, fixture, frames)
plan = [(3840, 2160, [0], 20)]
for w, h, cases, frames in plan:
    for case in cases:
        key = f'{w}-{case}'
        if key in results:
            print('skip', key, flush=True)
            continue
        log = Path(key + '.log')
        r = None
        for attempt in range(3):
            with log.open('wb') as f:
                r = subprocess.run([str(out / 'probe.exe'), str(w), str(h), str(frames), str(case), MODES],
                                   stdout=f)
            if r.returncode == 0:
                break
            import time
            time.sleep(3)
        text = re.sub(r'\x1b\[[0-9;]*m', '', log.read_text(errors='replace'))
        if r is None or r.returncode:
            raise SystemExit(f'{key} failed with {getattr(r, "returncode", None)}')
        lines = [s.split()[1:] for s in text.splitlines() if s.startswith('frame ')]
        values = np.array([s[2:] for s in lines], float)
        # columns: ms[0..10] then cpu[0..10]
        result = dict(modes=MODES, frames=2 * frames, size=[w, h], effect='saturation-1.3')
        per_mode = {}
        for mode in (0, 8, 9):
            col = values[:, mode]
            per_mode[str(mode)] = dict(
                p50=float(np.percentile(col, 50)),
                p95=float(np.percentile(col, 95)),
                min=float(col.min()))
        result['per_mode'] = per_mode
        # paired difference: mode 0 and the saturation variants share the same frame
        for mode in (8, 9):
            diff = values[:, mode] - values[:, 0]
            result['per_mode'][str(mode)]['paired_diff_p50'] = float(np.percentile(diff, 50))
            result['per_mode'][str(mode)]['paired_diff_p95'] = float(np.percentile(diff, 95))
        results[key] = result
        print(key, json.dumps(per_mode), flush=True)
        summary.write_text(json.dumps(results, indent=2) + '\n', newline='\n')
