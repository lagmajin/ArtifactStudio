"""CPU reference of the five exposure modes, compared with the GPU output.

usage: reference.py <graded.bin> <w> <h> <mode 301..305>

The definitions follow the CUDA reference (phase301_305/meter.cu) exactly.
"""
import numpy as np
from pathlib import Path
import sys

LUMA = np.array([0.2126, 0.7152, 0.0722])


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


def balance(y, c):
    return min(2.0, max(0.5, y / max(0.001, c)))


def gain_of(src, mode):
    p = src
    luma = p[..., :3] @ LUMA
    if mode == 304:
        mask = p[..., 3] > 0
        a = np.array([luma[mask].sum(), 0.0, 0.0, p[..., 3][mask].sum()])
    else:
        mask = p[..., 3] > 0.99
        if mode == 305:
            a = np.array([(p[..., 0][mask] / p[..., 3][mask]).sum(),
                          (p[..., 1][mask] / p[..., 3][mask]).sum(),
                          (p[..., 2][mask] / p[..., 3][mask]).sum(),
                          float(mask.sum())])
        else:
            y = luma[mask] / p[..., 3][mask]
            if mode == 302:
                v = np.log(np.maximum(0.001, y)).sum()
            elif mode == 303:
                v = (y * y).sum()
            else:
                v = y.sum()
            a = np.array([v, 0.0, 0.0, float(mask.sum())])
    if a[3] == 0:
        return np.array([1.0, 1.0, 1.0])
    if mode == 305:
        y = float(a[:3] @ LUMA) / a[3]
        return np.array([balance(y, a[0] / a[3]), balance(y, a[1] / a[3]), balance(y, a[2] / a[3])])
    y = a[0] / a[3]
    if mode == 302:
        y = float(np.exp(y))
    if mode == 303:
        y = float(np.sqrt(y))
    k = min(4.0, max(0.25, 0.18 / max(0.001, y)))
    return np.array([k, k, k])


path = Path(sys.argv[1])
w, h, mode = int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
src = chart(w, h)
gain = gain_of(src, mode)
expect = src.copy()
expect[..., :3] = src[..., :3] * gain
gpu = np.frombuffer(path.read_bytes(), dtype=np.float32).reshape(h, w, 4)
d = np.abs(gpu - expect)
m = d.max(axis=2)
print(path.name, f'{w}x{h}', 'mode', mode)
print('  gain:', ' '.join(f'{v:.9f}' for v in gain))
print('  components over 1e-5:', int((m > 1e-5).sum()), 'of', w * h)
print('  max |diff|:', float(m.max()), 'rms:', float(np.sqrt((m ** 2).mean())))
print('  alpha bit differences:', int((gpu[..., 3].view(np.uint32) !=
                                        expect[..., 3].astype(np.float32).view(np.uint32)).sum()))
print('  non finite:', int((~np.isfinite(gpu)).sum()))
