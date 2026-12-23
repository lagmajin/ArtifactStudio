"""Phase377: the incremental update probe.

It runs the incrementally updated probe over the same plates and rectangles as
the rectangle aggregated probe, and records the gain and the timing of the
update and of the reduction. The gain of the incremental path must match the
gain of the full frame aggregation, because the statistics of the frame are
preserved.
"""
import json
import os
import re
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[3]
out = root / 'output/ImageAlgebraLab/phase377_380'
os.chdir(out)
os.environ['PATH'] = str(root / 'out/build/x64-Debug-Agent-Clang24SLOC/WinPixEventRuntime/bin/x64') + \
    ';' + os.environ['VULKAN_SDK'] + '/Bin;' + os.environ['PATH']


def main():
    results = json.loads((out / 'results.json').read_text(encoding='utf-8'))
    report = {}
    for key, entry in results.items():
        plate, mode, tag = key.rsplit('-', 2)
        if tag == 'full':
            continue
        w, h = entry['size']
        rx0, ry0, rx1, ry1 = entry['rect']
        log = out / f'{plate}-{mode}-{tag}-update.log'
        with log.open('wb') as f:
            r = subprocess.run([str(out / 'probe_update.exe'), str(w), str(h), mode,
                                str(out / f'{plate}.rgba32f'), str(rx0), str(ry0), str(rx1), str(ry1)],
                               stdout=f)
        if r.returncode:
            raise SystemExit(f'{key}: update probe failed with {r.returncode}')
        text = re.sub(r'\x1b\[[0-9;]*m', '', log.read_text(errors='replace'))
        gain = None
        times = {}
        for line in text.splitlines():
            if line.startswith('gain gpu'):
                gain = [float(v) for v in line.split()[2:6]]
            if line.startswith('frames '):
                parts = line.split()
                times['update'] = float(parts[3])
                times['reduce'] = float(parts[5])
        if gain is None:
            raise SystemExit(f'{key}: no gain line')
        full_gain = results[f'{plate}-{mode}-full']['gain'][:3]
        report[key] = dict(gain=gain, full_gain=full_gain,
                            max_gain_diff_vs_full=max(abs(a - b) for a, b in zip(gain[:3], full_gain)),
                            times=times)
        print(f'{key:44} update gain {gain[0]:.4f} full {full_gain[0]:.4f} '
              f'diff {report[key]["max_gain_diff_vs_full"]:.2e} '
              f'update {times.get("update")} reduce {times.get("reduce")}')
    (out / 'update_report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
