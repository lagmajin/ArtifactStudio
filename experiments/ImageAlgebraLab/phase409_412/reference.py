"""CPU reference of the glow+unsharp pipeline with per-channel Curves LUT.

phase409_412 channel-curves variant of phase401_404/reference.py (shared LUT)
and phase187/reference.py (affine grade). The final op is three deterministic
monotone 256-entry curves (warm grade: R lift, G mild, B down) applied with the
same SDR clamp + nearest floor(x*255+0.5) index rule as the LUT shaders. The
GPU texture is RGBA32F with R/G/B holding the three curves; the shaders read
Lut[idx].r / .g / .b, so the CPU reference indexes LUT_R/G/B per channel.

Compared against GPU dumps graded.bin (folded, mode 9) and graded2.bin
(independent stage, mode 8).
"""
import numpy as np
from pathlib import Path
import sys

W9 = np.array([1, 8, 28, 56, 70, 56, 28, 8, 1], dtype=np.float64) / 256.0

LUT_T = np.arange(256, dtype=np.float64) / 255.0
_Q = LUT_T * (1.0 - LUT_T)
# Must match probe.cpp lutPx generation (float32 there, float64 reference here).
LUT_R = LUT_T + 0.08 * _Q
LUT_G = LUT_T + 0.03 * _Q
LUT_B = LUT_T - 0.05 * _Q
LUT = np.stack([LUT_R, LUT_G, LUT_B, np.ones_like(LUT_R)], axis=-1)  # (256,4)


def _indices(x):
    u = np.clip(x, 0.0, 1.0)
    idx = np.floor(u * 255.0 + 0.5).astype(np.int64)
    return np.clip(idx, 0, 255)


def apply_curves(rgb):
    """Apply R/G/B monotone tables per channel with clamp + nearest index.

    rgb is (..., 3) linear premultiplied colour. Alpha is handled by the caller
    and never enters here. HDR/negative values clamp to the table ends.
    """
    idx = _indices(rgb)                       # (...,3)
    r = LUT_R[idx[..., 0]]                    # (...)
    g = LUT_G[idx[..., 1]]
    b = LUT_B[idx[..., 2]]
    return np.stack([r, g, b], axis=-1)       # (...,3)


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
    out[..., :3] = apply_curves(out[..., :3])
    return out


path = Path(sys.argv[1])
w, h = int(sys.argv[2]), int(sys.argv[3])
cpu = pipeline(chart(w, h))
gpu = np.frombuffer(path.read_bytes(), dtype=np.float32).reshape(h, w, 4)
d = np.abs(gpu.astype(np.float64) - cpu)
m = d.max(axis=2)
print(path.name, f'{w}x{h}')
print('  components over 1e-3:', int((m > 1e-3).sum()), 'of', w * h)
print('  max |diff|:', float(m.max()), 'rms:', float(np.sqrt((m ** 2).mean())))
print('  alpha max diff:', float(np.abs(gpu[..., 3].astype(np.float64) - cpu[..., 3]).max()))
print('  gpu rgb range:', float(gpu[..., :3].min()), float(gpu[..., :3].max()))
print('  LUT monotone R/G/B:',
      bool(np.all(np.diff(LUT_R) >= 0)), bool(np.all(np.diff(LUT_G) >= 0)),
      bool(np.all(np.diff(LUT_B) >= 0)),
      'endpoints', float(LUT_R[0]), float(LUT_R[-1]), float(LUT_B[0]), float(LUT_B[-1]))
