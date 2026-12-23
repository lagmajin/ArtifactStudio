"""Phase373: proxy images for the visual review.

The proxy is the linear result converted to sRGB with exposure 0 and the range
clipped, as the evaluation plan requires. The PNG files are for the review only;
the measurement uses the raw float32 buffers.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(__file__).resolve().parents[3] / 'output/ImageAlgebraLab/phase373_376'


def to_srgb(linear):
    x = np.clip(linear, 0.0, 1.0)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - 0.055)


def main():
    results = json.loads((OUT / 'results.json').read_text(encoding='utf-8'))
    proxy = OUT / 'proxy'
    proxy.mkdir(parents=True, exist_ok=True)
    for key, entry in results.items():
        plate, mode = key.rsplit('-', 1)
        w, h = entry['size']
        graded = np.fromfile(OUT / f'{plate}-{mode}.bin', dtype=np.float32).reshape(h, w, 4)
        rgb = np.clip(to_srgb(graded[..., :3].astype(np.float64)), 0.0, 1.0)
        Image.fromarray((rgb * 255).round().astype(np.uint8)).save(proxy / f'{plate}-{mode}.png')
    # the baseline: the input without any gain
    for plate in sorted({k.rsplit('-', 1)[0] for k in results}):
        w, h = next(v['size'] for k, v in results.items() if k.rsplit('-', 1)[0] == plate)
        src = np.fromfile(OUT / f'{plate}.rgba32f', dtype=np.float32).reshape(h, w, 4)
        rgb = np.clip(to_srgb(src[..., :3].astype(np.float64)), 0.0, 1.0)
        Image.fromarray((rgb * 255).round().astype(np.uint8)).save(proxy / f'{plate}-base.png')
    print('proxy images:', len(list(proxy.glob('*.png'))))


if __name__ == '__main__':
    main()
