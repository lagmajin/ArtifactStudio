"""CPU reference of the phase365 auto exposure, compared with the GPU output.

usage: reference.py <graded.bin> <w> <h> [scale] [rectX0 rectY0 rectX1 rectY1]

The definition is the same as in the probe: the mean of the premultiplied RGB
over the opaque pixels of the aggregation area (the whole frame, or the
notified rectangle), then gain = clamp(key / luminance, 0.25, 4.0) with
key = 0.18, applied to the colour channels of the whole frame.
"""
import numpy as np
from pathlib import Path
import sys

KEY = 0.18
MIN_GAIN = 0.25
MAX_GAIN = 4.0


def chart(w, h, scale):
    x = np.arange(w)[None, :]
    y = np.arange(h)[:, None]
    a = np.where((x + y) % 79 < 5, 0.0,
                 np.where((x // 9 + y // 11) % 7 == 0, 0.5,
                          np.where(x % 128 < 8, 0.713, 1.0)))
    r = np.where(x % 128 < 8, 63.73, (x % 97) / 96.0 - 0.25) * a * scale
    g = ((x + y) % 31) / 30.0 * a * scale
    b = np.where(x % 113 == y % 113, 0.91, 0.18) * a * scale
    return np.stack([r, g, b, a], axis=-1)


path = Path(sys.argv[1])
w, h = int(sys.argv[2]), int(sys.argv[3])
scale = float(sys.argv[4]) if len(sys.argv) > 4 else 1.0
if len(sys.argv) > 8:
    rx0, ry0, rx1, ry1 = (int(v) for v in sys.argv[5:9])
else:
    rx0, ry0, rx1, ry1 = 0, 0, w, h
src = chart(w, h, scale)
area = src[ry0:ry1, rx0:rx1]
mask = area[..., 3] > 0
mean = area[..., :3][mask].mean(axis=0)
lum = float(np.dot(mean, np.array([0.2126, 0.7152, 0.0722])))
gain = min(max(KEY / lum, MIN_GAIN), MAX_GAIN)
expect = src.copy()
expect[..., :3] = src[..., :3] * gain
gpu = np.frombuffer(path.read_bytes(), dtype=np.float32).reshape(h, w, 4)
d = np.abs(gpu - expect)
m = d.max(axis=2)
print(path.name, f'{w}x{h}', 'scale', scale, 'area', (rx0, ry0, rx1, ry1))
print('  opaque pixels:', int(mask.sum()))
print('  mean rgb:', ' '.join(f'{v:.9f}' for v in mean))
print('  gain:', f'{gain:.9f}')
print('  components over 1e-5:', int((m > 1e-5).sum()), 'of', w * h)
print('  max |diff|:', float(m.max()), 'rms:', float(np.sqrt((m ** 2).mean())))
print('  alpha bit differences:', int((gpu[..., 3].view(np.uint32) !=
                                        expect[..., 3].astype(np.float32).view(np.uint32)).sum()))
print('  non finite:', int((~np.isfinite(gpu)).sum()))
