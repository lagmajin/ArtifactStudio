"""Phase389: the unclamped statistics behind the gains.

The gains of most modes hit a clamp, so the report shows the statistics that
produced them: the mean of the statistic, the gain before the clamp, and the
share of the pixels that take part in each statistic.
"""
import json
from pathlib import Path

import numpy as np

LUMA = np.array([0.2126, 0.7152, 0.0722])
OUT = Path(__file__).resolve().parents[3] / 'output/ImageAlgebraLab/phase389_392'
W, H = 3840, 2160


def main():
    report = {}
    for name in ('alphaHole', 'alphaRamp', 'hdr'):
        src = np.fromfile(OUT / f'{name}.rgba32f', dtype=np.float32).reshape(H, W, 4).astype(np.float64)
        luma = src[..., :3] @ LUMA
        alpha = src[..., 3]
        opaque = alpha > 0.99
        any_alpha = alpha > 0
        entry = dict(
            opaque_share=float(opaque.mean()),
            any_alpha_share=float(any_alpha.mean()),
            mean_luma_opaque=float((luma[opaque] / alpha[opaque]).mean()),
            mean_luma_all_alpha=float((luma[any_alpha] / alpha[any_alpha]).mean()),
            mean_luma_any_pixel=float(luma[any_alpha].mean()),
            rgb_max=float(src[..., :3].max()),
        )
        # the alpha weighted mean of mode 304, with the weight applied twice and once
        if any_alpha.any():
            twice = (luma[any_alpha] * alpha[any_alpha]).sum() / alpha[any_alpha].sum()
            once = luma[any_alpha].sum() / alpha[any_alpha].sum()
            entry['mode304_mean_double'] = float(twice)
            entry['mode304_mean_once'] = float(once)
            entry['mode304_gain_double'] = float(min(4.0, max(0.25, 0.18 / max(0.001, twice))))
            entry['mode304_gain_once'] = float(min(4.0, max(0.25, 0.18 / max(0.001, once))))
        report[name] = entry
        print(name, json.dumps(entry, indent=2))
    (OUT / 'statistics.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
