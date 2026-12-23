"""Phase385: the offline check of both reductions against the CPU reference."""
import json
from pathlib import Path

import numpy as np

LUMA = np.array([0.2126, 0.7152, 0.0722])
OUT = Path(__file__).resolve().parents[3] / 'output/ImageAlgebraLab/phase385_388'


def balance(y, c):
    return min(2.0, max(0.5, y / max(0.001, c)))


def gain_of(src, mode):
    luma = src[..., :3] @ LUMA
    mask = src[..., 3] > 0.99
    if mode == 305:
        a = np.array([(src[..., 0][mask] / src[..., 3][mask]).sum(),
                      (src[..., 1][mask] / src[..., 3][mask]).sum(),
                      (src[..., 2][mask] / src[..., 3][mask]).sum(),
                      float(mask.sum())])
        y = float(a[:3] @ LUMA) / a[3]
        return np.array([balance(y, a[0] / a[3]), balance(y, a[1] / a[3]), balance(y, a[2] / a[3])])
    y = luma[mask] / src[..., 3][mask]
    k = min(4.0, max(0.25, 0.18 / max(0.001, y.mean())))
    return np.array([k, k, k])


def main():
    results = json.loads((OUT / 'results.json').read_text(encoding='utf-8'))
    report = {}
    for key, entry in results.items():
        w, h = entry['size']
        mode = entry['mode']
        src = np.fromfile(OUT / f'chart-{w}x{h}.rgba32f', dtype=np.float32).reshape(h, w, 4).astype(np.float64)
        cpu = gain_of(src, mode)
        single = np.array(entry['gain_single'][:3])
        parallel = np.array(entry['gain_parallel'][:3])
        report[key] = dict(size=[w, h], mode=mode,
                           gain_cpu=[float(v) for v in cpu],
                           gain_single=[float(v) for v in single],
                           gain_parallel=[float(v) for v in parallel],
                           single_max_diff=float(np.abs(single - cpu).max()),
                           parallel_max_diff=float(np.abs(parallel - cpu).max()),
                           single_vs_parallel=float(np.abs(single - parallel).max()),
                           times=entry['times'])
        print(f'{key:18} cpu {cpu[0]:.9f} single diff {report[key]["single_max_diff"]:.2e} '
              f'parallel diff {report[key]["parallel_max_diff"]:.2e} '
              f'single {entry["times"]["single"]:.4f} parallel '
              f'{entry["times"]["slice"] + entry["times"]["final"]:.4f}')
    (OUT / 'report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
