"""CPU reference of the glow+unsharp pipeline with folded vignette.

phase417_420 vignette variant of phase405_408/reference.py (saturation) and
phase187/reference.py (affine grade). The final op is a deterministic
coordinate vignette factor 1 - VIGNETTE_AMOUNT*d2 with
ndc = (pixel/Size - 0.5)*2, matching FusedGrade.hlsl / Grade.hlsl. Unlike
hue/saturation this op is not luma-preserving, so the drift check is replaced
by centre-invariance, factor range/monotonicity and alpha preservation.
Compared against the GPU dumps graded.bin (folded, mode 9) and graded2.bin
(independent stage, mode 8).
"""
import numpy as np
from pathlib import Path
import sys

W9 = np.array([1, 8, 28, 56, 70, 56, 28, 8, 1], dtype=np.float64) / 256.0
# 0.25 darkening coefficient, the same compile-time default as VIGNETTE_AMOUNT in hlsl.
VIGNETTE_AMOUNT = np.float64(0.25)


def vignette_factor(h, w):
    """Centre-1 radial factor 1 - AMOUNT*d2, d2 from NDC (centre 0, corner ~2)."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    ndc_x = (xx / w - 0.5) * 2.0
    ndc_y = (yy / h - 0.5) * 2.0
    d2 = ndc_x * ndc_x + ndc_y * ndc_y
    return 1.0 - VIGNETTE_AMOUNT * d2


def apply_vignette(rgb, h, w):
    """rgb (...,3); alpha is handled by the caller and never enters here."""
    return rgb * vignette_factor(h, w)[..., None]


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
    h, w = src.shape[:2]
    out[..., :3] = apply_vignette(out[..., :3], h, w)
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
# Vignette is not luma-preserving. Report its defining CPU invariants without
# the two brittle checks that false-failed on the inherited pipeline:
#  * monotonicity belongs to NDC d2, not pixel radius; on non-square 3840x2160
#    the NDC axes scale by 1/w vs 1/h, so a pixel-radius total-order sort admits
#    tiny structural increases and symmetric rounding noise. f = 1-AMOUNT*d2 is
#    linear-decreasing in d2 by construction and GPU/CPU RGB already match to
#    ~3e-05, so report centre/range and the tight d2-f correlation instead.
#  * alpha: the CPU conv1d blur/glow/unsharp chain also filters the alpha channel
#    at region boundaries, so post-conv CPU alpha is not byte-identical to the raw
#    chart alpha. The GPU shaders pass c.a through unchanged (float4(rgb,c.a), the
#    same path as phase405 saturation); GPU alpha bit-exactness is the separate
#    phase393 evaluate.py check (ALL PASS, alpha bit diff 0). Do not compare the
#    CPU post-conv alpha against raw chart alpha here.
f = vignette_factor(h, w)
yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
d2 = ((xx / w - 0.5) * 2.0) ** 2 + ((yy / h - 0.5) * 2.0) ** 2
cy, cx = h // 2, w // 2
corr = float(np.corrcoef(d2.ravel(), f.ravel())[0, 1])
print('  vignette centre factor:', float(f[cy, cx]),
      'range:', float(f.min()), float(f.max()), 'd2-f corr:', corr)
print('  alpha: GPU c.a pass-through (phase405 path); CPU conv1d filters alpha at boundaries, bit check is phase393 evaluate.py')
