"""Collect fresh D3D12 measurements and audit each resolution separately."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

import numpy as np
from reference import audit

parser = argparse.ArgumentParser()
parser.add_argument("--compact", action="store_true")
compact = parser.parse_args().compact
root = Path(__file__).resolve().parents[3]
out = root / 'output/ImageAlgebraLab/phase188'
exe = out / 'probe.exe'
os.environ['PATH'] = os.pathsep.join([
    str(root / 'out/build/x64-Debug-Agent-Clang24SLOC/WinPixEventRuntime/bin/x64'),
    str(Path(os.environ['VULKAN_SDK']) / 'Bin'), os.environ['PATH']])
run = Path(tempfile.mkdtemp(prefix='measure-', dir=out))
print(run, flush=True)
assets = [exe, *sorted(out.glob('*.dxil'))]
hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in assets}
modes = [0, 6, 7, 8, 9]


def percentiles(values):
    return dict(p50=float(np.median(values)), p95=float(np.percentile(values, 95)))


passed = True
for w, h, frames in [(3840, 2160, 20), (7680, 4320, 10)]:
    folder = run / f'{w}x{h}'
    folder.mkdir()
    for shader in assets[1:]:
        (folder / shader.name).write_bytes(shader.read_bytes())
    log = folder / 'probe.log'
    with log.open('wb') as stream:
        subprocess.run([exe, str(w), str(h), str(frames), '0', '0,6,7,8,9'] + (['compact'] if compact else []),
                       cwd=folder, stdout=stream, stderr=subprocess.STDOUT, check=True)
    lines = re.sub(r'\x1b\[[0-9;]*m', '', log.read_text(errors='replace')).splitlines()
    rows = [s.split()[1:] for s in lines if s.startswith('frame ')]
    ids = [(int(row[0]), int(row[1])) for row in rows]
    if ids != [(r, i) for r in range(2) for i in range(frames)] or any(len(row)!=24 for row in rows):
        raise ValueError(f'Incomplete frame log: {log}')
    ms = np.array([row[2:13] for row in rows], float)
    if not np.isfinite(ms[:, modes]).all() or (ms[:, modes] <= 0).any():
        raise ValueError(f'Invalid GPU timestamps: {log}')
    checks = audit(folder, w, h, compact)
    valid = all(item['passed'] for item in checks.values())
    passed &= valid
    pairs = {}
    for a, b in [(6,0), (7,0), (8,0), (9,0), (7,6), (9,8), (6,8), (7,9)]:
        diff = ms[:, a] - ms[:, b]
        med = np.median(diff.reshape(2, frames), axis=1)
        direction = 'inconclusive'
        if valid and med[0]*med[1] > 0:
            direction = 'slower' if med[0] > 0 else 'faster'
        pairs[f'{a}-{b}'] = dict(**percentiles(diff), rounds=med.tolist(), direction=direction)
    result = dict(lut='R16_512' if compact else 'RGBA32_256', size=[w,h], fixture=0, frames=len(rows), sha256=hashes,
                  gpu=next(s for s in lines if s.startswith('gpu ')),
                  gpu_ms={m:percentiles(ms[:,m]) for m in modes}, paired_ms=pairs,
                  audit=checks, passed=valid)
    (folder / 'summary.json').write_text(json.dumps(result, indent=2, allow_nan=False)+'\n',
                                         encoding='utf-8', newline='\n')
    print(folder.name, valid, pairs, flush=True)
if not passed:
    raise SystemExit('Numerical comparison failed. See per-resolution summary.json.')
