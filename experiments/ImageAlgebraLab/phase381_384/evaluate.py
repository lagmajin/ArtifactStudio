"""Phase381: the offline check of the incremental update.

For every case it compares the GPU gain against the CPU double precision
reference of the new content over the whole frame, and reports the timing
structure.
"""
import json
from pathlib import Path

import numpy as np

LUMA = np.array([0.2126, 0.7152, 0.0722])
OUT = Path(__file__).resolve().parents[3] / 'output/ImageAlgebraLab/phase381_384'


def balance(y, c):
    return min(2.0, max(0.5, y / max(0.001, c)))


def gain_of(src, mode):
    luma = src[..., :3] @ LUMA
    if mode == 304:
        mask = src[..., 3] > 0
        a = np.array([luma[mask].sum(), 0.0, 0.0, src[..., 3][mask].sum()])
    else:
        mask = src[..., 3] > 0.99
        if mode == 305:
            a = np.array([(src[..., 0][mask] / src[..., 3][mask]).sum(),
                          (src[..., 1][mask] / src[..., 3][mask]).sum(),
                          (src[..., 2][mask] / src[..., 3][mask]).sum(),
                          float(mask.sum())])
        else:
            y = luma[mask] / src[..., 3][mask]
            if mode == 302:
                v = np.log(np.maximum(0.001, y)).sum()
            elif mode == 303:
                v = (y * y).sum()
            else:
                v = y.sum()
            a = np.array([v, 0.0, 0.0, float(mask.sum())])
    if a[3] == 0:
        return np.array([1.0, 1.0, 1.0])
    if mode == 305:
        y = float(a[:3] @ LUMA) / a[3]
        return np.array([balance(y, a[0] / a[3]), balance(y, a[1] / a[3]), balance(y, a[2] / a[3])])
    y = a[0] / a[3]
    if mode == 302:
        y = float(np.exp(y))
    if mode == 303:
        y = float(np.sqrt(y))
    k = min(4.0, max(0.25, 0.18 / max(0.001, y)))
    return np.array([k, k, k])


def main():
    results = json.loads((OUT / 'results.json').read_text(encoding='utf-8'))
    report = {}
    for key, entry in results.items():
        w, h = entry['size']
        mode = entry['mode']
        gpu = np.array(entry['gain'][:3])
        # the new content, which is what the incremental path must reproduce
        tag = key.split('-')[1]
        rect_size = {'tile16': 16, 'rect64': 64, 'rect256': 256}[tag]
        new = np.fromfile(OUT / f'new-{w}x{h}-{rect_size}.rgba32f', dtype=np.float32)
        new = new.reshape(h, w, 4).astype(np.float64)
        cpu = gain_of(new, mode)
        diff = np.abs(gpu - cpu)
        times = entry['times']
        report[key] = dict(size=[w, h], rect=entry['rect'], mode=mode,
                            gain_gpu=[float(v) for v in gpu],
                            gain_cpu=[float(v) for v in cpu],
                            gain_max_diff=float(diff.max()),
                            times=times,
                            update_over_full=times['update'] / times['full'],
                            incremental_over_full=(times['update'] + times['reduce']) / times['full'])
        print(f'{key:28} gain {gpu[0]:.6f} cpu {cpu[0]:.6f} diff {diff.max():.2e} '
              f'full {times["full"]:.4f} update {times["update"]:.4f} reduce {times["reduce"]:.4f} '
              f'ratio {(times["update"] + times["reduce"]) / times["full"]:.3f}')
    (OUT / 'report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
