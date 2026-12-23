"""Phase377: the offline check of the rectangle aggregated exposure.

For every plate, mode and rectangle it compares the GPU gain against the CPU
double precision reference computed over the same rectangle, and then measures
what the rectangle driven gain does to the frame: the difference against the
full frame gain, and the change of the pixels outside the rectangle.
"""
import json
from pathlib import Path

import numpy as np

LUMA = np.array([0.2126, 0.7152, 0.0722])
OUT = Path(__file__).resolve().parents[3] / 'output/ImageAlgebraLab/phase377_380'


def balance(y, c):
    return min(2.0, max(0.5, y / max(0.001, c)))


def gain_of(src, mode, rect):
    """The gain of one mode, over the given rectangle (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = rect
    area = src[y0:y1, x0:x1]
    luma = area[..., :3] @ LUMA
    if mode == 304:
        mask = area[..., 3] > 0
        a = np.array([luma[mask].sum(), 0.0, 0.0, area[..., 3][mask].sum()])
    else:
        mask = area[..., 3] > 0.99
        if mode == 305:
            a = np.array([(area[..., 0][mask] / area[..., 3][mask]).sum(),
                          (area[..., 1][mask] / area[..., 3][mask]).sum(),
                          (area[..., 2][mask] / area[..., 3][mask]).sum(),
                          float(mask.sum())])
        else:
            y = luma[mask] / area[..., 3][mask]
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
        plate, mode, tag = key.rsplit('-', 2)
        mode = int(mode)
        w, h = entry['size']
        rect = entry['rect']
        src = np.fromfile(OUT / f'{plate}.rgba32f', dtype=np.float32).reshape(h, w, 4).astype(np.float64)
        gpu = np.array(entry['gain'][:3])
        cpu = gain_of(src, mode, tuple(rect))
        diff = np.abs(gpu - cpu)
        # what the rectangle gain does to the frame against the full frame gain
        full_key = f'{plate}-{mode}-full'
        full_gain = np.array(results[full_key]['gain'][:3])
        rect_gain_ratio = gpu / np.maximum(full_gain, 1e-8)
        # the luma of the pixels outside the rectangle, under both gains
        mask = np.ones((h, w), dtype=bool)
        mask[rect[1]:rect[3], rect[0]:rect[2]] = False
        luma = src[..., :3] @ LUMA
        outside = luma[mask]
        if outside.size:
            # the luma scales linearly with the gain, so the outside region
            # changes by the ratio of the rectangle gain to the full frame gain
            before_mean = float(outside.mean())
            after_mean = before_mean * float(gpu.mean())
            shift = after_mean - before_mean
        else:
            # the full frame case: there is nothing outside the rectangle
            before_mean = after_mean = shift = float('nan')
        report[key] = dict(
            rect=rect, size=[w, h],
            gain_gpu=[float(v) for v in gpu],
            gain_cpu=[float(v) for v in cpu],
            gain_max_diff=float(diff.max()),
            full_frame_gain=[float(v) for v in full_gain],
            gain_ratio_to_full=[float(v) for v in rect_gain_ratio],
            outside_luma_mean_before=before_mean,
            outside_luma_mean_after_rect_gain=after_mean,
            outside_luma_shift=shift,
            gain_at_clamp=bool(np.any((gpu >= 4.0 - 1e-6) | (gpu <= 0.25 + 1e-6))),
        )
        r = report[key]
        print(f'{key:44} gain {gpu[0]:.4f} cpu {cpu[0]:.4f} diff {diff.max():.1e} '
              f'full {full_gain[0]:.4f} outside luma {r["outside_luma_mean_before"]:.5f}'
              f'->{r["outside_luma_mean_after_rect_gain"]:.5f} clamp {r["gain_at_clamp"]}')
    (OUT / 'report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
