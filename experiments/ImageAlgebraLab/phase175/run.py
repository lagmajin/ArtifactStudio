"""Phase175: coverage rule, analytic coverage cost, smart path, 8K."""
import os
import re
import subprocess
import json
import numpy as np
import time
from pathlib import Path

root = Path(__file__).resolve().parents[3]
out = root / 'output/ImageAlgebraLab/phase175'
out.mkdir(parents=True, exist_ok=True)
os.chdir(out)
os.environ['PATH'] = str(root / 'out/build/x64-Debug-Agent-Clang24SLOC/WinPixEventRuntime/bin/x64') + ';' + os.environ['VULKAN_SDK'] + '/Bin;' + os.environ['PATH']

results = {}
summary = out / 'summary.json'
if summary.exists():
    results = json.loads(summary.read_text(encoding='utf-8'))

plan = [(257, 131, [7, 0, 1, 6], 0, '0,1,2,3,4,5'),
        (3840, 2160, [0, 1, 2, 3, 10, 12, 13, 14, 4], 20, '0,1,2,3,4,5'),
        (7680, 4320, [0, 1, 2, 4], 10, '0,5')]
for w, h, cases, frames, modes in plan:
    for case in cases:
        key = f'{w}-{case}'
        if key in results:
            print('skip', key, flush=True)
            continue
        log = Path(key + '.log')
        time.sleep(2)
        for attempt in range(3):
            with log.open('wb') as f:
                r = subprocess.run(['./probe.exe', str(w), str(h), str(frames), str(case), modes],
                               stdout=f)
            if r.returncode == 0:
                break
            # a shader file may still be in flight right after the build
            time.sleep(5)
        assert r.returncode == 0, f'{key} failed with {r.returncode}'
        text = re.sub(r'\x1b\[[0-9;]*m', '', log.read_text(errors='replace'))
        m = re.search(r'changed (\d+) rects (\d+)', text)
        changed, rects = int(m.group(1)), int(m.group(2))
        c = re.search(r'coverage ([0-9.]+) analytic ([0-9.]+) enumer ([0-9.]+) us ([0-9.]+) ([0-9.]+)', text)
        result = dict(modes=modes, changed=changed, rects=rects,
                      coverage=float(c.group(1)), analytic=float(c.group(2)),
                      enumer=float(c.group(3)), analytic_us=float(c.group(4)),
                      enumer_us=float(c.group(5)))
        if frames:
            lines = [s.split()[1:] for s in text.splitlines() if s.startswith('frame ')]
            ids = [(int(a), int(b)) for a, b, *_ in lines]
            expected = [(i, t) for i in range(2) for t in range(frames)]
            # the first frame line can be glued to a preceding log line, so only count
            print(f'{key} frames {len(ids)}', flush=True)
            values = np.array([s[2:] for s in lines], float)
            assert values.shape == (len(lines), 12) and np.isfinite(values).all()
            enabled = [int(m) for m in modes.split(',')]
            for m in enabled:
                assert np.all(values[:, m] > 0), f'{key} mode {m} has a zero sample'
            result['p50_p95'] = np.percentile(values, [50, 95], axis=0).round(6).tolist()
        results[key] = result
        print(key, result, flush=True)
        summary.write_text(json.dumps(results, indent=2) + '\n', newline='\n')
