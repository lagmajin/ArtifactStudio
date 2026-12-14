"""Phase183: the path selection threshold per resolution."""
import os
import re
import subprocess
import json
import numpy as np
from pathlib import Path

root = Path(__file__).resolve().parents[3]
out = root / 'output/ImageAlgebraLab/phase183'
out.mkdir(parents=True, exist_ok=True)
os.chdir(out)
os.environ['PATH'] = str(root / 'out/build/x64-Debug-Agent-Clang24SLOC/WinPixEventRuntime/bin/x64') + \
    ';' + os.environ['VULKAN_SDK'] + '/Bin;' + os.environ['PATH']

results = {}
summary = out / 'summary.json'
if summary.exists():
    results = json.loads(summary.read_text(encoding='utf-8'))

# mode 0 is the full update, mode 3 the rectangle driven partial update with the
# indirect list, mode 5 the same with the per tile flag (the only variant that
# works above 65535 tiles, so 8K uses it alone).
CASES = [10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22]
plan = [(1920, 1080, CASES, 20, '0,3,5'),
        (3840, 2160, CASES, 20, '0,3,5'),
        (7680, 4320, CASES, 10, '0,5')]
for w, h, cases, frames, modes in plan:
    for case in cases:
        key = f'{w}-{case}'
        if key in results:
            print('skip', key, flush=True)
            continue
        log = Path(key + '.log')
        with log.open('wb') as f:
            r = subprocess.run([str(out / 'probe.exe'), str(w), str(h), str(frames), str(case), modes],
                               stdout=f)
        text = re.sub(r'\x1b\[[0-9;]*m', '', log.read_text(errors='replace'))
        if r.returncode:
            raise SystemExit(f'{key} failed with {r.returncode}')
        lines = [s.split()[1:] for s in text.splitlines() if s.startswith('frame ')]
        values = np.array([s[2:] for s in lines], float)
        result = dict(modes=modes, frames=2 * frames)
        result['p50_p95'] = np.percentile(values, [50, 95], axis=0).round(6).tolist()
        results[key] = result
        print(key, json.dumps(result['p50_p95'][0][:7]), flush=True)
        summary.write_text(json.dumps(results, indent=2) + '\n', newline='\n')
