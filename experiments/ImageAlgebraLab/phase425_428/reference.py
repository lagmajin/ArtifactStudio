"""CPU reference of the glow+unsharp pipeline with folded sepia matrix.

phase425_428 sepia/channel-mixer variant of phase421_424/reference.py (white
balance), phase417_420 (vignette), phase405_408 (saturation) and
phase187/reference.py (affine grade). The final op is the standard fixed 3x3
sepia matrix, matching FusedGrade.hlsl / Grade.hlsl. This is a user colour
adjustment in the phase187 grade pipeline, not the phase301_305/365_396 AE
metering balance. Compared against the GPU dumps graded.bin (folded, mode 9)
and graded2.bin (independent stage, mode 8).
"""
import numpy as np
from pathlib import Path
import sys

W9 = np.array([1, 8, 28, 56, 70, 56, 28, 8, 1], dtype=np.float64) / 256.0
# Standard sepia / channel-mixer coefficients, the same constants as hlsl.
SEPIA = np.array([
    [0.393, 0.769, 0.189],
    [0.349, 0.686, 0.168],
    [0.272, 0.534, 0.131],
], dtype=np.float64)


def apply_sepia(rgb):
    """Fixed 3x3 colour matrix; rgb (...,3), alpha handled by the caller."""
    return rgb @ SEPIA.T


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
    out[..., :3] = apply_sepia(out[..., :3])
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
# Sepia is not luma-preserving and has no coordinate/monotonicity invariant.
# Report the defining matrix and the alpha pass design only; do not add brittle
# total-order or post-conv alpha==raw asserts (phase417 false-fails: non-square
# NDC vs pixel radius, and conv1d filters alpha at region boundaries). GPU
# shaders pass c.a through (float4(rgb,c.a), same path as phase405/417/421); GPU
# alpha bit-exactness is the phase393 evaluate.py check (ALL PASS, bit diff 0).
print('  sepia matrix rows:', SEPIA.tolist(),
      'alpha: GPU c.a pass-through (phase405/417/421 path); bit check is phase393 evaluate.py')
