"""Phase373: the offline check of the photographic exposure results.

For every plate and mode it compares the GPU gain against the CPU double
precision reference, and measures the response of the graded surface: the
share of pixels that fall below zero or above one, the luminance change, and
the channel balance.
"""
import json
from pathlib import Path

import numpy as np

LUMA = np.array([0.2126, 0.7152, 0.0722])
OUT = Path(__file__).resolve().parents[3] / 'output/ImageAlgebraLab/phase373_376'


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


def stats(src, graded):
    lum0 = src[..., :3] @ LUMA
    lum1 = graded[..., :3] @ LUMA
    h, w = src.shape[:2]
    centre = slice(h // 4, 3 * h // 4), slice(w // 4, 3 * w // 4)
    neg = float((graded[..., :3] < 0).any(axis=2).mean())
    over = float((graded[..., :3] > 1).any(axis=2).mean())
    # the alpha comparison is done on the float32 buffers: viewing float64 as
    # uint32 would double the element count
    a_src = np.ascontiguousarray(src[..., 3].astype(np.float32)).view(np.uint32)
    a_graded = np.ascontiguousarray(graded[..., 3].astype(np.float32)).view(np.uint32)
    return dict(
        negative_share=neg,
        over_one_share=over,
        luma_mean_before=float(lum0.mean()),
        luma_mean_after=float(lum1.mean()),
        luma_median_before=float(np.median(lum0)),
        luma_median_after=float(np.median(lum1)),
        luma_centre_mean_before=float(lum0[centre].mean()),
        luma_centre_mean_after=float(lum1[centre].mean()),
        channel_mean_after=[float(v) for v in graded[..., :3].reshape(-1, 3).mean(axis=0)],
        alpha_bit_differences=int((a_graded != a_src).sum()),
        non_finite=int((~np.isfinite(graded)).sum()),
    )


def main():
    results = json.loads((OUT / 'results.json').read_text(encoding='utf-8'))
    report = {}
    for key, entry in results.items():
        plate, mode = key.rsplit('-', 1)
        mode = int(mode)
        w, h = entry['size']
        src = np.fromfile(OUT / f'{plate}.rgba32f', dtype=np.float32).reshape(h, w, 4).astype(np.float64)
        graded = np.fromfile(OUT / f'{plate}-{mode}.bin', dtype=np.float32).reshape(h, w, 4).astype(np.float64)
        expect_gain = gain_of(src, mode)
        gain = np.array(entry['gain'][:3])
        diff = np.abs(gain - expect_gain)
        expect = src.copy()
        expect[..., :3] = src[..., :3] * expect_gain
        d = np.abs(graded - expect)
        m = d.max(axis=2)
        report[key] = dict(
            size=[w, h],
            gain_gpu=[float(v) for v in gain],
            gain_cpu=[float(v) for v in expect_gain],
            gain_max_diff=float(diff.max()),
            pixel_max_diff=float(m.max()),
            pixel_rms=float(np.sqrt((m ** 2).mean())),
            pixels_over_1e5=int((m > 1e-5).sum()),
            stats=stats(src, graded),
        )
        print(f'{key}: gain gpu {gain} cpu {expect_gain} diff {diff.max():.2e} '
              f'pixel max {m.max():.2e} neg {report[key]["stats"]["negative_share"]:.4f} '
              f'over {report[key]["stats"]["over_one_share"]:.4f}')
    (OUT / 'report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
