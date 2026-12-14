"""Phase174: editor reported rectangles vs frame wide detection."""
import os
import re
import subprocess
import json
import numpy as np
from pathlib import Path

root = Path(__file__).resolve().parents[3]
out = root / 'output/ImageAlgebraLab/phase174'
out.mkdir(parents=True, exist_ok=True)
os.chdir(out)
os.environ['PATH'] = str(root / 'out/build/x64-Debug-Agent-Clang24SLOC/WinPixEventRuntime/bin/x64') + ';' + os.environ['VULKAN_SDK'] + '/Bin;' + os.environ['PATH']

results = {}
summary = out / 'summary.json'
if summary.exists():
    results = json.loads(summary.read_text(encoding='utf-8'))
for w, h, cases in [(257, 131, [7, 0, 1, 6]), (3840, 2160, [1, 5, 6, 0, 2, 8, 9, 10, 3, 4])]:
    for case in cases:
        key = f'{w}-{case}'
        if key in results:
            print('skip', key, flush=True)
            continue
        log = Path(key + '.log')
        with log.open('wb') as f:
            subprocess.run(['./probe.exe', str(w), str(h), '20' if w > 257 else '0', str(case)],
                           stdout=f, check=True)
        text = re.sub(r'\x1b\[[0-9;]*m', '', log.read_text(errors='replace'))
        changed = int(re.search(r'changed (\d+) rects (\d+)', text).group(1))
        rects = int(re.search(r'changed (\d+) rects (\d+)', text).group(2))
        coverage = float(re.search(r'coverage ([0-9.]+)', text).group(1))
        result = dict(changed=changed, rects=rects, coverage=coverage)
        if w > 257:
            lines = [s.split()[1:] for s in text.splitlines() if s.startswith('frame ')]
            assert [(int(a), int(b)) for a, b, *_ in lines] == [(i, t) for i in range(2) for t in range(20)]
            values = np.array([s[2:] for s in lines], float)
            assert values.shape == (40, 8) and np.all(values > 0) and np.isfinite(values).all()
            result['p50_p95'] = np.percentile(values, [50, 95], axis=0).round(6).tolist()
        results[key] = result
        print(key, result, flush=True)
        Path('summary.json').write_text(json.dumps(results, indent=2) + '\n', newline='\n')
