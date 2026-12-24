"""Collect fresh D3D12 measurements for phase365_374 and audit the 4K dumps.

The probe prints one row per frame with the GPU timestamp for every mode.
Pairs are always evaluated inside the same sample (the same frame), never
across rows, because the absolute time drifts between runs.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

import numpy as np
from reference import audit

root = Path(__file__).resolve().parents[3]
out = root / 'output/ImageAlgebraLab/phase365_374'
exe = out / 'probe.exe'
sdkDxc = Path('C:/Program Files (x86)/Windows Kits/10/bin/10.0.26100.0/x64')
dxcDir = Path(os.environ['VULKAN_SDK']) / 'Bin' if os.environ.get('VULKAN_SDK') else sdkDxc
os.environ['PATH'] = os.pathsep.join([
    str(root / 'out/build/x64-Debug-Agent/WinPixEventRuntime/bin/x64'),
    str(dxcDir), os.environ['PATH']])
run = Path(tempfile.mkdtemp(prefix='measure-', dir=out))
print(run, flush=True)
assets = [exe, *sorted(out.glob('*.dxil'))]
hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in assets}
# 0 base, 1 grade, 2 hue, 3 sat, 4 lut16, 5 lut8, 6 lutm, 7 lutt, 8 lutrev, 9 accum
modes = list(range(10))
pairs = [(1, 0), (2, 1), (3, 1), (4, 1), (5, 4), (6, 1), (7, 1), (8, 1), (9, 1), (8, 4), (9, 4)]


def percentiles(values):
    return dict(p50=float(np.median(values)), p95=float(np.percentile(values, 95)))


passed = True
for w, h, frames in [(3840, 2160, 20), (7680, 4320, 10)]:
    folder = run / f'{w}x{h}'
    folder.mkdir()
    for shader in assets[1:]:
        (folder / shader.name).write_bytes(shader.read_bytes())
    log = folder / 'probe.log'
    # Dumps at both resolutions: the 8K path is audited too, and the disk has
    # room for the ~2.7 GB of 8K surfaces.
    with log.open('wb') as stream:
        subprocess.run([exe, str(w), str(h), str(frames), ','.join(map(str, modes)), 'dump'],
                       cwd=folder, stdout=stream, stderr=subprocess.STDOUT, check=True)
    lines = re.sub(r'\x1b\[[0-9;]*m', '', log.read_text(errors='replace')).splitlines()
    rows = [s.split()[1:] for s in lines if s.startswith('frame ')]
    ids = [(int(row[0]), int(row[1])) for row in rows]
    if ids != [(r, i) for r in range(2) for i in range(frames)] or any(len(row) != 22 for row in rows):
        raise ValueError(f'Incomplete frame log: {log}')
    ms = np.array([row[2:12] for row in rows], float)
    if not np.isfinite(ms).all() or (ms <= 0).any():
        raise ValueError(f'Invalid GPU timestamps: {log}')
    checks = audit(folder, w, h)
    valid = all(item['passed'] for item in checks.values())
    passed &= valid
    table = {}
    for a, b in pairs:
        diff = ms[:, a] - ms[:, b]
        med = np.median(diff.reshape(2, frames), axis=1)
        direction = 'inconclusive'
        if valid and med[0] * med[1] > 0:
            direction = 'slower' if med[0] > 0 else 'faster'
        table[f'{a}-{b}'] = dict(**percentiles(diff), rounds=med.tolist(), direction=direction)
    result = dict(size=[w, h], fixture=0, frames=len(rows), sha256=hashes,
                  gpu=next(s for s in lines if s.startswith('gpu ')),
                  gpu_ms={m: percentiles(ms[:, m]) for m in modes}, paired_ms=table,
                  audit=checks, passed=valid)
    (folder / 'summary.json').write_text(json.dumps(result, indent=2, allow_nan=False) + '\n',
                                         encoding='utf-8', newline='\n')
    print(folder.name, valid, table, flush=True)
if not passed:
    raise SystemExit('Numerical comparison failed. See per-resolution summary.json.')
