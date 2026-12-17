"""Cheap numerical checks for Theory.md. No GPU and no large allocations.

Each section prints the claimed bound next to the measured number so the
theory note only keeps statements that the numbers support.
"""
import sys
from pathlib import Path

import numpy as np

from reference import trilinear, tetrahedral, table32, SIZE

DUMP = Path(__file__).resolve().parents[3] / 'output/ImageAlgebraLab/phase365_374'


def mixed_term():
    """Trilinear reproduces multilinear functions exactly, tetrahedral does not."""
    n = 2
    t = np.zeros((n, n, n, 4))
    t[..., 3] = 1
    for b in range(n):
        for g in range(n):
            for r in range(n):
                t[b, g, r, :3] = float(r * g * b)
    steps = np.linspace(0, 1, 17)
    x, y, z = np.meshgrid(steps, steps, steps, indexing='ij')
    c = np.stack([x, y, z], -1)
    exact = x * y * z
    tri = trilinear(t, c)[..., 0]
    tet = tetrahedral(t, c)[..., 0]
    print(f'mixed term xyz on 2^3: trilinear max {np.abs(tri - exact).max():.3e} '
          f'(bound 0), tetrahedral max {np.abs(tet - exact).max():.3e} (bound 2/(3*sqrt3)=0.385)')


def capacity():
    """Shared-memory 16F LUT: capacity and the error of its resolution."""
    table = table32()[:, :, :, :3]
    steps = np.linspace(0, 1, 40)
    x, y, z = np.meshgrid(steps, steps, steps, indexing='ij')
    c = np.stack([x, y, z], -1)
    from reference import lut_continuous
    truth = lut_continuous(x, y, z)
    print(f'{"n":>3} {"KiB":>7} {"max err":>9}')
    for n in [5, 9, 13, 15, 17, 33]:
        coarse = table32()[::SIZE // (n - 1), ::SIZE // (n - 1), ::SIZE // (n - 1), :3]
        if coarse.shape[0] != n:
            # resample the fp64 function on the coarse grid instead
            i = np.arange(n) / (n - 1)
            bb, gg, rr = np.meshgrid(i, i, i, indexing='ij')
            coarse = lut_continuous(rr, gg, bb)
        est = trilinear(np.concatenate([coarse, np.ones(coarse.shape[:3] + (1,))], -1), c)
        err = np.abs(est - truth).max()
        print(f'{n:3d} {n ** 3 * 8 / 1024:7.1f} {err:9.3e}')


def cost_model():
    reads = np.array([1., 4., 8.])
    ms = np.array([0.118, 0.219, 0.404])
    a = np.polyfit(reads, ms, 1)
    print(f'cost fit: {a[1]:.4f} + {a[0]:.4f} * reads; '
          f'residuals {np.round(ms - np.polyval(a, reads), 4).tolist()}')


def hardware_models(folder=None, stride=8):
    """Which simple model explains the 16F hardware sample error?

    Candidates: fp32 trilinear (the reference), quantized weights, and lerps
    rounded to half precision at each step. The model with the smallest error
    against the GPU output is the best supported mechanism.
    """
    folder = folder or next(iter(sorted(DUMP.glob('measure-*'))), None)
    path = folder / '3840x2160' if folder else None
    if not path or not (path / 'grade.bin').exists():
        print('hardware models: no 4K dump, skipped')
        return
    w, h = 3840, 2160
    c = np.memmap(path / 'grade.bin', dtype='<f4', mode='r', shape=(h, w, 4))[::stride, ::stride, :3].astype(np.float64)
    got = np.memmap(path / 'lut16.bin', dtype='<f4', mode='r', shape=(h, w, 4))[::stride, ::stride, :3].astype(np.float64)
    half = np.fromfile(path / 'table16.bin', dtype=np.uint16).view(np.float16).astype(np.float64)
    table = half.reshape(SIZE, SIZE, SIZE, 4)

    t = np.clip(c, 0, 1) * (SIZE - 1)
    lo = np.floor(t).astype(np.int64)
    hi = np.minimum(lo + 1, SIZE - 1)
    f = t - lo
    x0, y0, z0 = lo[..., 0], lo[..., 1], lo[..., 2]
    x1, y1, z1 = hi[..., 0], hi[..., 1], hi[..., 2]

    def at(x, y, z):
        return table[z, y, x, :3]

    def run(weight_bits=None, half_steps=False):
        def mix(a, b, w):
            r = a + (b - a) * w[..., None]
            return np.float16(r).astype(np.float64) if half_steps else r
        w = f
        if weight_bits:
            scale = float(1 << weight_bits)
            w = np.round(f * scale) / scale
        c00 = mix(at(x0, y0, z0), at(x1, y0, z0), w[..., 0])
        c10 = mix(at(x0, y1, z0), at(x1, y1, z0), w[..., 0])
        c01 = mix(at(x0, y0, z1), at(x1, y0, z1), w[..., 0])
        c11 = mix(at(x0, y1, z1), at(x1, y1, z1), w[..., 0])
        return mix(mix(c00, c10, w[..., 1]), mix(c01, c11, w[..., 1]), w[..., 2])

    models = {
        'fp32 trilinear': run(),
        'weights 8bit': run(8),
        'weights 10bit': run(10),
        'half after each lerp': run(half_steps=True),
        'half after each lerp, weights 8bit': run(8, True),
    }
    for name, model in models.items():
        d = np.abs(model - got)
        print(f'{name:34s} max {d.max():.3e} rms {np.sqrt((d * d).mean()):.3e}')


if __name__ == '__main__':
    mixed_term()
    capacity()
    cost_model()
    if '--dump' in sys.argv:
        hardware_models()
