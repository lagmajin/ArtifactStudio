"""Error budget for the glow radius reduction, and the speed it would buy.

The glow of the blurred surface uses a 9 tap kernel (radius 4) and the unsharp uses
another 9 tap kernel (radius 4), so the fused stage reads the blur surface with a
halo of 8 pixels and moves 4.00 times the output pixels. Reducing the glow radius to
2 (a 5 tap kernel) shrinks the halo to 6 pixels and the traffic ratio to 1.89, which
the measured bandwidth model puts at the 4K 1 ms target. This script quantifies the
error that approximation introduces, using the same fixed chart as the GPU probes.
"""
import numpy as np

W9 = np.array([1, 8, 28, 56, 70, 56, 28, 8, 1], dtype=np.float64) / 256.0
W5 = np.array([1, 4, 6, 4, 1], dtype=np.float64) / 16.0
W7 = np.array([1, 6, 15, 20, 15, 6, 1], dtype=np.float64) / 64.0


def chart(w, h):
    x = np.arange(w)[None, :]
    y = np.arange(h)[:, None]
    a = np.where((x + y) % 79 < 5, 0.0,
                 np.where((x // 9 + y // 11) % 7 == 0, 0.5,
                          np.where(x % 128 < 8, 0.713, 1.0)))
    r = np.where(x % 128 < 8, 63.73, (x % 97) / 96.0 - 0.25) * a
    g = ((x + y) % 31) / 30.0 * a
    b = np.where(x % 113 == y % 113, 0.91, 0.18) * a
    return np.stack([r, g, b], axis=-1), a


def conv1d(img, k, axis):
    """Separable convolution with clamped edges."""
    n = len(k)
    r = n // 2
    pad = [(0, 0)] * 3
    pad[axis] = (r, r)
    p = np.pad(img, pad, mode='edge')
    out = np.zeros_like(img)
    for i, w in enumerate(k):
        sl = [slice(None)] * 3
        sl[axis] = slice(i, i + img.shape[axis])
        out += w * p[tuple(sl)]
    return out


def blur(img, k):
    return conv1d(conv1d(img, k, 1), k, 0)


def pipeline(src, glow_kernel):
    b = blur(src, W9)
    bright = np.maximum(b - 1.0, 0.0)
    glow = blur(bright, glow_kernel)
    g = b + 0.5 * glow
    sharp = blur(g, W9)
    return g + 0.75 * (g - sharp)


for w, h in ((257, 131), (1920, 1080)):
    src, alpha = chart(w, h)
    strict = pipeline(src, W9)
    for name, kern in (('r3', W7), ('r2', W5)):
        approx = pipeline(src, kern)
        d = np.abs(strict - approx)
        m = d.max(axis=2)
        print(f'{w}x{h} {name}: max |diff| {d.max():.6g}, rms {np.sqrt((d**2).mean()):.6g}, '
              f'over 0.05: {int((m > 0.05).sum())} of {w*h}')
