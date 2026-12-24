"""phase413_416: isolated 8K timing run for the phase409_412 Curves LUT harness.

Operational companion to phase409_412/run.py (4K only). The 8K probe run writes
graded.bin/graded2.bin/A.bin/B.bin at ~530MB each and overwrites the CWD dumps,
so it must run in a separate output directory (output/ImageAlgebraLab/phase413_416),
copied from a built phase409_412 output (probe.exe + all *.dxil).

This wrapper does NOT build and does NOT change hlsl/probe. It only:
  * creates the isolated output dir,
  * copies probe.exe and *.dxil from a source output (default phase409_412),
  * prepends WinPixEventRuntime/bin/x64 and VULKAN_SDK/Bin to PATH
    (manual probe launch otherwise exits 0xC0000135 STATUS_DLL_NOT_FOUND),
  * runs: probe.exe 7680 4320 10 0 "0,8,9" with binary stdout to 8k-0.log
    (avoids PowerShell `*>` UTF-16 redirection, which breaks byte parsers),
  * retries up to 3 times (first PSO creation can fail on a cold run),
  * parses `frame ` rows and writes summary_8k.json per-mode p50/p95/min and
    paired mode8/mode9 differences against mode0.

The existing hand-run 8k-0.log in output/phase413_416 is UTF-16 and is kept as
the original rc=0 evidence; re-running this wrapper replaces it with a bytes
log and produces summary_8k.json. 8K CPU reference comparison is intentionally
not done here (4K LUT correctness belongs to phase401_404 / phase409_412).
"""
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

import numpy as np

root = Path(__file__).resolve().parents[3]
lab = root / 'experiments/ImageAlgebraLab'
out = root / 'output/ImageAlgebraLab/phase413_416'
src_out = root / 'output/ImageAlgebraLab/phase409_412'
out.mkdir(parents=True, exist_ok=True)

pix = root / 'out/build/x64-Debug-Agent-Clang24SLOC/WinPixEventRuntime/bin/x64'
os.environ['PATH'] = str(pix) + ';' + os.environ['VULKAN_SDK'] + '/Bin;' + os.environ['PATH']

MODES = '0,8,9'
W, H, FRAMES, CASE = 7680, 4320, 10, 0


def stage_binaries():
    if not (out / 'probe.exe').exists():
        if not (src_out / 'probe.exe').exists():
            raise SystemExit(f'probe.exe missing in source output {src_out}; build phase409_412 first')
        shutil.copy2(src_out / 'probe.exe', out / 'probe.exe')
    for dxil in src_out.glob('*.dxil'):
        dst = out / dxil.name
        if not dst.exists():
            shutil.copy2(dxil, dst)


def run_probe():
    log = out / '8k-0.log'
    r = None
    for attempt in range(3):
        with log.open('wb') as f:
            r = subprocess.run(
                [str(out / 'probe.exe'), str(W), str(H), str(FRAMES), str(CASE), MODES],
                cwd=out, stdout=f, stderr=subprocess.STDOUT)
        if r.returncode == 0:
            return log
        time.sleep(3)
    raise SystemExit(f'8K probe failed rc={getattr(r, "returncode", None)}; see {log}')


def parse(log: Path):
    text = log.read_bytes().decode('utf-8', errors='replace')
    rows = [s.split()[1:] for s in text.splitlines() if s.startswith('frame ')]
    if not rows:
        raise SystemExit(f'no frame rows in {log} (UTF-16 hand-run log? re-run via this wrapper)')
    values = np.array(rows, dtype=float)
    result = dict(modes=MODES, frames=2 * FRAMES, size=[W, H], effect='channel-curves-rgb-8k-isolated')
    per_mode = {}
    for mode in (0, 8, 9):
        col = values[:, mode]
        per_mode[str(mode)] = dict(
            p50=float(np.percentile(col, 50)),
            p95=float(np.percentile(col, 95)),
            min=float(col.min()))
    for mode in (8, 9):
        diff = values[:, mode] - values[:, 0]
        per_mode[str(mode)]['paired_diff_p50'] = float(np.percentile(diff, 50))
        per_mode[str(mode)]['paired_diff_p95'] = float(np.percentile(diff, 95))
    result['per_mode'] = per_mode
    (out / 'summary_8k.json').write_text(json.dumps(result, indent=2) + '\n',
                                         encoding='utf-8', newline='\n')
    print(json.dumps(per_mode), flush=True)
    return result


def main():
    stage_binaries()
    log = run_probe()
    parse(log)


if __name__ == '__main__':
    main()
