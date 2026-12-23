"""Phase389: the offline check of the semi transparent and HDR materials.

For every material and mode it compares the GPU gain against the CPU double
precision reference of the same definition, and measures the response: the
share of pixels below zero or above one, the luminance change, and the channel
balance. It also reports what the alpha weighted mode 304 would give if the
weight were applied once (the premultiplied luma already carries the alpha).
"""
import json
from pathlib import Path

import numpy as np

LUMA = np.array([0.2126, 0.7152, 0.0722])
OUT = Path(__file__).resolve().parents[3] / 'output/ImageAlgebraLab/phase389_392'


def balance(y, c):
    return min(2.0, max(0.5, y / max(0.001, c)))


def gain_of(src, mode, weighted_once=False):
    luma = src[..., :3] @ LUMA
    if mode == 304:
        mask = src[..., 3] > 0
        alpha = src[..., 3]
        if weighted_once:
            # the premultiplied luma already carries the alpha, so weighting it
            # once more is the double weighting of the reference definition
            a = np.array([luma[mask].sum(), 0.0, 0.0, alpha[mask].sum()])
        else:
            a = np.array([(luma[mask] * alpha[mask]).sum(), 0.0, 0.0, alpha[mask].sum()])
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
        name, mode = key.rsplit('-', 1)
        mode = int(mode)
        w, h = entry['size']
        src = np.fromfile(OUT / f'{name}.rgba32f', dtype=np.float32).reshape(h, w, 4).astype(np.float64)
        gpu = np.array(entry['gain'][:3])
        cpu = gain_of(src, mode)
        once = gain_of(src, mode, weighted_once=True) if mode == 304 else None
        expect = src.copy()
        expect[..., :3] = src[..., :3] * cpu
        graded = expect
        lum0 = src[..., :3] @ LUMA
        lum1 = graded[..., :3] @ LUMA
        # the shares of the input itself, so that the effect of the gain can be
        # told apart from the properties of the chart
        base_neg = float((src[..., :3] < 0).any(axis=2).mean())
        base_over = float((src[..., :3] > 1).any(axis=2).mean())
        report[key] = dict(material=name, mode=mode,
                           gain_gpu=[float(v) for v in gpu],
                           gain_cpu=[float(v) for v in cpu],
                           gain_max_diff=float(np.abs(gpu - cpu).max()),
                           gain_304_weighted_once=[float(v) for v in once] if once is not None else None,
                           over_one_share=float((graded > 1).any(axis=2).mean()),
                           over_one_share_input=base_over,
                           negative_share=float((graded < 0).any(axis=2).mean()),
                           negative_share_input=base_neg,
                           luma_mean_before=float(lum0.mean()),
                           luma_mean_after=float(lum1.mean()),
                           channel_mean_after=[float(v) for v in graded.reshape(-1, 3).mean(axis=0)])
        r = report[key]
        extra = ''
        if once is not None:
            extra = f' 304(once) {once[0]:.6f}'
        print(f'{key:18} gpu {gpu[0]:.6f} cpu {cpu[0]:.6f} diff {r["gain_max_diff"]:.1e}'
              f'{extra} over1 {r["over_one_share"]:.4f} neg {r["negative_share"]:.4f} '
              f'luma {r["luma_mean_before"]:.5f}->{r["luma_mean_after"]:.5f}')
    (OUT / 'report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
