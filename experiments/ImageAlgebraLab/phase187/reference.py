"""CPU reference of the graded pipeline, compared with the GPU output."""
import numpy as np
from pathlib import Path
import sys

W9 = np.array([1, 8, 28, 56, 70, 56, 28, 8, 1], dtype=np.float64) / 256.0
GAIN = np.array([1.02, 1.0, 0.98], dtype=np.float64)
LIFT = np.array([0.01, -0.005, 0.02], dtype=np.float64)


def chart(w, h):
    x = np.arange(w)[None, :]
    y = np.arange(h)[:, None]
    a = np.where((x + y) % 79 < 5, 0.0,
                 np.where((x // 9 + y // 11) % 7 == 0, 0.5,
                          np.where(x % 128 < 8, 0.713, 1.0)))
    r = np.where(x % 128 < 8, 63.73, (x % 97) / 96.0 - 0.25) * a
    g = ((x + y) % 31) / 30.0 * a
    b = np.where(x % 113 == y % 113, 0.91, 0.18) * a
    return np.stack([r, g, b, a], axis=-1)


def conv1d(img, k, axis):
    n = len(k)
    r = n // 2
    pad = [(0, 0)] * 3
    pad[axis] = (r, r)
    p = np.pad(img, pad, mode='edge')
    o = np.zeros_like(img)
    for i, w in enumerate(k):
        sl = [slice(None)] * 3
        sl[axis] = slice(i, i + img.shape[axis])
        o += w * p[tuple(sl)]
    return o


def pipeline(src):
    b = conv1d(conv1d(src, W9, 1), W9, 0)
    bright = np.maximum(b[..., :3] - 1.0, 0.0)
    glow = conv1d(conv1d(bright, W9, 1), W9, 0)
    g = b.copy()
    g[..., :3] = b[..., :3] + 0.5 * glow
    sharp = conv1d(conv1d(g, W9, 1), W9, 0)
    out = g.copy()
    out[..., :3] = g[..., :3] + 0.75 * (g[..., :3] - sharp[..., :3])
    out[..., :3] = out[..., :3] * GAIN + LIFT
    return out


path = Path(sys.argv[1])
w, h = int(sys.argv[2]), int(sys.argv[3])
cpu = pipeline(chart(w, h))
gpu = np.frombuffer(path.read_bytes(), dtype=np.float32).reshape(h, w, 4)
d = np.abs(gpu - cpu)
m = d.max(axis=2)
print(path.name, f'{w}x{h}')
print('  components over 1e-3:', int((m > 1e-3).sum()), 'of', w * h)
print('  max |diff|:', float(m.max()), 'rms:', float(np.sqrt((m ** 2).mean())))
