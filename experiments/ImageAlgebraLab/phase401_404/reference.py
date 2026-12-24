"""CPU reference of the glow+unsharp pipeline with a folded 1D curves LUT.

phase401_404 LUT/Curves variant of phase397_400/reference.py (hue) and
phase187/reference.py (affine grade). The final op is a 256-entry monotone
curves table applied with the same SDR clamp + nearest floor(x*255+0.5) index
rule as FusedGrade.hlsl / Grade.hlsl. Compared against GPU dumps graded.bin
(folded, mode 9) and graded2.bin (independent stage, mode 8).

The LUT is the same deterministic four-rule curve as probe.cpp:
    t = i/255,  y = t + 0.06*t*(1-t),  R=G=B=y, A=1.
Curves are an SDR 0..1 tone map: HDR (>1) and negative values clamp to the
table ends, matching saturate() in the shaders.
"""
import numpy as np
from pathlib import Path
import sys

W9 = np.array([1, 8, 28, 56, 70, 56, 28, 8, 1], dtype=np.float64) / 256.0

LUT_T = np.arange(256, dtype=np.float64) / 255.0
LUT_Y = LUT_T + 0.06 * LUT_T * (1.0 - LUT_T)  # monotone contrast curve
LUT = np.stack([LUT_Y, LUT_Y, LUT_Y, np.ones_like(LUT_Y)], axis=-1)  # (256,4)


def apply_curves(rgb):
    """Apply the shared 256-entry table per channel with clamp + nearest index.

    rgb is (..., 3) linear premultiplied colour. Alpha is handled by the caller
    and never enters here. HDR/negative values clamp to the table ends.
    """
    u = np.clip(rgb, 0.0, 1.0)
    idx = np.floor(u * 255.0 + 0.5).astype(np.int64)
    idx = np.clip(idx, 0, 255)
    # idx is (...,3) channel indices into the shared monotone curve LUT_Y (256,);
    # advanced indexing returns (...,3). LUT (256,4) is the RGBA table matching
    # probe.cpp's uploaded texture (A=1); CPU RGB application uses the Y curve.
    return LUT_Y[idx]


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
# LUT/Curves checks: alpha is preserved by the pipeline, output stays in the
# SDR mapped range, and the table is monotone (a Curves property).
print('  alpha max diff:', float(np.abs(gpu[..., 3].astype(np.float64) - cpu[..., 3]).max()))
print('  gpu rgb range:', float(gpu[..., :3].min()), float(gpu[..., :3].max()))
print('  LUT monotone:', bool(np.all(np.diff(LUT_Y) >= 0.0)), 'range', float(LUT_Y[0]), float(LUT_Y[-1]))
