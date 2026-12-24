"""CPU reference of the glow+unsharp pipeline with a folded hue rotation.

phase397_400 hue variant of phase187/reference.py: the final per-channel affine
grade is replaced by a Rec.709 luma-axis hue rotation (Rodrigues around the
white-black axis), matching FusedGrade.hlsl / Grade.hlsl. Compared against the
GPU dumps graded.bin (folded, mode 9) and graded2.bin (independent stage, mode 8).
"""
import numpy as np
from pathlib import Path
import sys

W9 = np.array([1, 8, 28, 56, 70, 56, 28, 8, 1], dtype=np.float64) / 256.0
LUMA = np.array([0.2126, 0.7152, 0.0722], dtype=np.float64)
# 30 degrees, the same default as HUE_ANGLE in the hlsl.
HUE_ANGLE = np.float64(0.5235987756)
K_AXIS = (LUMA / np.linalg.norm(LUMA)).reshape(1, 1, 3)


def hue_rotate(rgb):
    """Rotate every RGB vector around the Rec.709 luma axis by HUE_ANGLE.

    Rodrigues with axis k = LUMA/|LUMA|. The component along the axis is kept,
    so luma Y = LUMA . rgb is unchanged. rgb is (..., 3); alpha is handled by
    the caller and never enters here.
    """
    c = np.cos(HUE_ANGLE)
    s = np.sin(HUE_ANGLE)
    vc = rgb * c
    kv = np.cross(np.broadcast_to(K_AXIS, rgb.shape), rgb)
    ks = kv * s
    axis_dot = (rgb * K_AXIS).sum(axis=-1, keepdims=True)
    kd = K_AXIS * axis_dot * (1.0 - c)
    return vc + ks + kd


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
    out[..., :3] = hue_rotate(out[..., :3])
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
# Luma preservation check on the CPU reference itself: hue rotation must keep
# Y = LUMA . rgb to floating point precision.
pre = cpu.copy()
post_rgb = hue_rotate(pre[..., :3])
y_before = pre[..., :3] @ LUMA
y_after = post_rgb @ LUMA
print('  hue luma drift max:', float(np.abs(y_after - y_before).max()))
