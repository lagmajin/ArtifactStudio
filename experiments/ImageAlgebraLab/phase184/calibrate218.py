"""Calibrate mode 4 against the partial backend it actually dispatches."""
import json
import os
from pathlib import Path
import subprocess

import numpy as np


def threshold(full, fixed, slope):
    if not all(np.isfinite(x) and x > 0 for x in (full, fixed, slope)):
        raise ValueError("invalid timing model")
    return float(np.clip((full - fixed) / slope, 0, 1))


def fit(samples):
    c, full, partial = np.asarray(samples, dtype=float).T
    if (len(c) < 3 or c[0] != 0 or not np.all(np.diff(c) > 0)
            or not np.all(c <= 1) or not np.all(np.isfinite(samples))
            or not np.all(full > 0) or not np.all(partial > 0)):
        raise ValueError("need zero and two distinct positive coverage points")
    fixed = partial[0]
    slope = np.median((partial[1:] - fixed) / c[1:])
    cost = np.median(full)
    return dict(full_ms=float(cost), fixed_ms=float(fixed), slope_ms=float(slope),
                threshold=threshold(cost, fixed, slope))


def parse(log, frames, tiles, cut):
    partial = 3 if tiles <= 65535 else 5
    routes = [s.split()[1:] for s in log.splitlines() if s.startswith('route ')]
    (route,) = routes
    count, total, selected = map(int, route)
    if total != tiles or not 0 <= count <= tiles:
        raise ValueError("invalid coverage")
    c = count / tiles
    if selected != (partial if c < cut else 0):
        raise ValueError("probe selected wrong backend")
    rows = [s.split()[1:] for s in log.splitlines() if s.startswith('frame ')]
    ids = [(int(r[0]), int(r[1])) for r in rows]
    if ids != [(i, j) for i in range(2) for j in range(frames)]:
        raise ValueError("missing or duplicate timing samples")
    data = np.asarray(rows, float)
    if data.shape != (2 * frames, 14):
        raise ValueError("unexpected frame format")
    gpu = data[:, [2, 2 + partial, 6]]
    if not np.all(np.isfinite(gpu) & (gpu > 0)):
        raise ValueError("invalid timestamps")
    p50, p95 = np.percentile(gpu, [50, 95], axis=0)
    best = int(np.argmin(p50[:2]))
    return dict(coverage=c, selected=selected, p50_ms=p50.tolist(), p95_ms=p95.tolist(),
                fixed_regret=float(p50[int(c < .90)] / p50[best] - 1),
                model_regret=float(p50[int(c < cut)] / p50[best] - 1),
                adaptive_p95_ratio=float(p95[2] / p95[best]))


def evaluate(width, height, frames, run):
    tiles = ((width + 15) // 16) * ((height + 15) // 16)
    backend = 3 if tiles <= 65535 else 5

    def measure(case, cut):
        args = [width, height, frames, case, f'0,4,{backend}', repr(cut)]
        return parse(run(list(map(str, args))), frames, tiles, cut)

    training = {k: measure(k, .9) for k in (0, 2, 3)}
    model = fit([[r['coverage'], *r['p50_ms'][:2]] for r in training.values()])
    test = {k: measure(k, model['threshold']) for k in (1, 4, *range(8, 23))}
    old, new = [float(np.mean([r[key] for r in test.values()]))
                for key in ('fixed_regret', 'model_regret')]
    worst = max(r['adaptive_p95_ratio'] for r in test.values())
    return dict(backend=backend, training=training, model=model, validation=test,
                mean_fixed_regret=old, mean_model_regret=new,
                worst_p95_ratio=worst, candidate=new < old and worst < 1.10)


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[3]
    out = root / 'output/ImageAlgebraLab/phase184'
    pix = root / 'out/build/x64-Debug-Agent-Clang24SLOC/WinPixEventRuntime/bin/x64'
    os.environ['PATH'] = os.pathsep.join((str(pix), str(Path(os.environ['VULKAN_SDK']) / 'Bin'),
                                         os.environ['PATH']))

    def launch(args):
        log = out / f'cal218-{args[0]}-{args[3]}.log'
        with log.open('wb') as stream:
            subprocess.run([str(out / 'probe.exe'), *args], cwd=out, stdout=stream, check=True)
        return log.read_text(errors='replace')

    for w, h in [(1920, 1080), (3840, 2160), (7680, 4320)]:
        report = evaluate(w, h, 20, launch)
        (out / f'cal218-{w}.json').write_text(json.dumps(report, indent=2, allow_nan=False),
                                              encoding='utf-8')
        print(w, report['model'], report['candidate'])
