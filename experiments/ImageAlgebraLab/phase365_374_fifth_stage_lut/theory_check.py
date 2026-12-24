"""Cheap numerical checks for Theory.md. No GPU and no large allocations.

Each section prints the claimed bound next to the measured number so the
theory note only keeps statements that the numbers support.
"""
import sys
from pathlib import Path

import numpy as np

from reference import trilinear, tetrahedral, table32, lut_continuous, SIZE

DUMP = Path(__file__).resolve().parents[3] / 'output/ImageAlgebraLab/phase365_374'


def _halton(n, base):
    out = np.zeros(n)
    for i in range(n):
        f, r, j = 1.0, 0.0, i + 1
        while j > 0:
            f /= base
            r += f * (j % base)
            j //= base
        out[i] = r
    return out


def _sample_points(n=20000):
    return np.stack([_halton(n, 2), _halton(n, 3), _halton(n, 5)], -1)


def _srgb_to_linear(v):
    v = np.asarray(v, dtype=np.float64)
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def _linear_to_srgb(v):
    v = np.asarray(v, dtype=np.float64)
    return np.where(v <= 0.0031308, v * 12.92, 1.055 * np.maximum(v, 0) ** (1 / 2.4) - 0.055)


_M1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929],
                [0.2119034982, 0.6806995451, 0.1073969566],
                [0.0883024619, 0.2817188376, 0.6299787005]])
_M2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468],
                [1.9779984951, -2.4285922050, 0.4505937099],
                [0.0259040371, 0.7827717662, -0.8086757660]])


def _oklab(c):
    return np.cbrt(c @ _M1.T) @ _M2.T


def _oklab_inv(lab):
    return (lab @ np.linalg.inv(_M2).T) ** 3 @ np.linalg.inv(_M1).T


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
    for n in [5, 9, 13, 15, 16, 17, 33]:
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


def p5_search(folder=None, stride=8):
    """Brute force the filter model family against the 16F hardware sample.

    Dimensions: weight bits (exact, 6..12), lerp accumulation (fp32 or rounded
    to half after every lerp), texel coordinate (exact or the fp32 uvw path the
    shader computes), and the lerp axis order. The residual is also correlated
    with the local corner range to tell an interpolation artifact (grows with
    the range) from a value precision artifact (grows with the value).
    """
    folder = folder or next(iter(sorted(DUMP.glob('measure-*'))), None)
    path = folder / '3840x2160' if folder else None
    if not path or not (path / 'grade.bin').exists():
        print('P5: no 4K dump, skipped')
        return
    w, h = 3840, 2160
    c = np.memmap(path / 'grade.bin', dtype='<f4', mode='r', shape=(h, w, 4))[::stride, ::stride, :3].astype(np.float64)
    got = np.memmap(path / 'lut16.bin', dtype='<f4', mode='r', shape=(h, w, 4))[::stride, ::stride, :3].astype(np.float64)
    half = np.fromfile(path / 'table16.bin', dtype=np.uint16).view(np.float16).astype(np.float64)
    table = half.reshape(SIZE, SIZE, SIZE, 4)

    def interp(lo, hi, f, order, half_steps):
        def at(i, j, k):
            p = (lo[..., 0] + i, lo[..., 1] + j, lo[..., 2] + k)
            p = tuple(np.minimum(q, SIZE - 1) for q in p)
            return table[p[2], p[1], p[0], :3]
        corners = {(i, j, k): at(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)}
        for axis in order:
            for key in [key for key in corners if key[axis] == 0]:
                other = tuple(1 if d == axis else key[d] for d in range(3))
                r = corners[key] + (corners[other] - corners[key]) * f[..., axis, None]
                if half_steps:
                    r = np.float16(r).astype(np.float64)
                corners[key] = r
        return corners[(0, 0, 0)]

    t_exact = np.clip(c, 0, 1) * (SIZE - 1)
    uvw = (np.float32(t_exact) + np.float32(.5)) / np.float32(SIZE)
    t_fp32 = np.clip((uvw * np.float32(SIZE) - np.float32(.5)).astype(np.float64), 0, SIZE - 1)
    results = []
    for coord_name, t in [('exact', t_exact), ('fp32uvw', t_fp32)]:
        lo = np.floor(t).astype(np.int64)
        hi = np.minimum(lo + 1, SIZE - 1)
        f = t - lo
        for order in [(0, 1, 2), (2, 1, 0), (0, 2, 1)]:
            for bits in [None, 6, 7, 8, 9, 10, 11, 12]:
                ff = f if bits is None else np.round(f * (1 << bits)) / (1 << bits)
                for half_steps in (False, True):
                    err = np.abs(interp(lo, hi, ff, order, half_steps) - got)
                    results.append((float(np.sqrt((err * err).mean())), float(err.max()),
                                    f'{coord_name} order{order} bits{bits} half{int(half_steps)}'))
    results.sort()
    print(f'P5 search: {len(results)} models, best by rms:')
    for rms, mx, name in results[:5]:
        print(f'  {name:34s} rms {rms:.3e} max {mx:.3e}')
    print(f'P5 family range: rms {results[0][0]:.3e}..{results[-1][0]:.3e}')
    # Maybe the filtering accumulates in fp32 but the final sample is stored
    # with a reduced mantissa. Sweep the kept mantissa bits of the result.
    def round_mantissa(v, bits):
        u = v.astype(np.float32).view(np.uint32)
        shift = 23 - bits
        add = (1 << (shift - 1)) - 1 + ((u >> shift) & 1)
        u = (u + add) & ~np.uint32((1 << shift) - 1)
        return u.view(np.float32).astype(np.float64)
    lo = np.floor(t_exact).astype(np.int64)
    hi = np.minimum(lo + 1, SIZE - 1)
    f = t_exact - lo
    exact_model = interp(lo, hi, f, (0, 1, 2), False)
    for bits in [8, 9, 10, 11, 12, 13]:
        d = np.abs(round_mantissa(exact_model, bits) - got)
        print(f'final mantissa {bits:2d} bits: max {d.max():.3e} rms {np.sqrt((d * d).mean()):.3e}')
    # Is the residual an interpolation artifact or a value precision one?
    lo = np.floor(t_exact).astype(np.int64)
    hi = np.minimum(lo + 1, SIZE - 1)
    f = t_exact - lo
    corners = np.stack([table[np.minimum(lo[..., 2] + k, SIZE - 1), np.minimum(lo[..., 1] + j, SIZE - 1),
                              np.minimum(lo[..., 0] + i, SIZE - 1), :3]
                        for i in (0, 1) for j in (0, 1) for k in (0, 1)])
    spread = corners.max(0) - corners.min(0)
    ref = interp(lo, hi, f, (0, 1, 2), False)
    res = np.abs(ref - got)
    ratio = res[spread > 1e-3] / spread[spread > 1e-3]
    print(f'residual vs 8-corner spread: corr {np.corrcoef(spread.ravel(), res.ravel())[0, 1]:.3f}, '
          f'ratio p50 {np.median(ratio):.3e} p99 {np.percentile(ratio, 99):.3e} (2^-11={2 ** -11:.3e})')
    print(f'residual vs value: corr {np.corrcoef(np.abs(ref).ravel(), res.ravel())[0, 1]:.3f}')


def axis_decomposition(folder=None, stride=8):
    """Where inside the cell does the 16F filter residual live?

    Bins the fractional coordinate per axis and reports max/RMS of the
    residual against the fp64 trilinear. A residual that vanishes at f=0 and
    peaks at f=0.5 is an interpolation artifact. A flat one is a value or table
    artifact. Single-axis subsets isolate the 1D lerp from the 3D combination.
    """
    folder = folder or next(iter(sorted(DUMP.glob('measure-*'))), None)
    path = folder / '3840x2160' if folder else None
    if not path or not (path / 'grade.bin').exists():
        print('axis decomposition: no 4K dump, skipped')
        return
    w, h = 3840, 2160
    c = np.memmap(path / 'grade.bin', dtype='<f4', mode='r', shape=(h, w, 4))[::stride, ::stride, :3].astype(np.float64)
    got = np.memmap(path / 'lut16.bin', dtype='<f4', mode='r', shape=(h, w, 4))[::stride, ::stride, :3].astype(np.float64)
    t = np.clip(c, 0, 1) * (SIZE - 1)
    lo = np.floor(t).astype(np.int64)
    hi = np.minimum(lo + 1, SIZE - 1)
    f = t - lo
    half = np.fromfile(path / 'table16.bin', dtype=np.uint16).view(np.float16).astype(np.float64)
    table = half.reshape(SIZE, SIZE, SIZE, 4)

    def at(x, y, z):
        return table[z, y, x, :3]

    def mix(a, b, w):
        return a + (b - a) * w[..., None]

    x0, y0, z0 = lo[..., 0], lo[..., 1], lo[..., 2]
    x1, y1, z1 = hi[..., 0], hi[..., 1], hi[..., 2]
    c00 = mix(at(x0, y0, z0), at(x1, y0, z0), f[..., 0])
    c10 = mix(at(x0, y1, z0), at(x1, y1, z0), f[..., 0])
    c01 = mix(at(x0, y0, z1), at(x1, y0, z1), f[..., 0])
    c11 = mix(at(x0, y1, z1), at(x1, y1, z1), f[..., 0])
    ref = mix(mix(c00, c10, f[..., 1]), mix(c01, c11, f[..., 1]), f[..., 2])
    res = np.abs(ref - got)
    names = 'xyz'
    print('in-cell position (8 bins per axis), residual max / rms:')
    for axis in range(3):
        bins = np.clip((f[..., axis] * 8).astype(np.int64), 0, 7)
        row = []
        for b in range(8):
            d = res[bins == b]
            row.append(f'{d.max():.1e}/{np.sqrt((d * d).mean()):.1e}' if d.size else 'n/a')
        print(f'  {names[axis]}: ' + '  '.join(row))
    for axis in range(3):
        others = [a for a in range(3) if a != axis]
        single = (f[..., axis] > 0.02) & (f[..., others[0]] < 0.01) & (f[..., others[1]] < 0.01)
        d = res[single]
        print(f'  single axis {names[axis]}: n {d.size} max {d.max(initial=0):.3e} rms {(np.sqrt((d * d).mean()) if d.size else 0):.3e}')
    # Residual versus the mixed term of the cell fractions: the product is the
    # part that trilinear reproduces exactly and tetrahedral does not.
    mixed = (f[..., 0] * f[..., 1] * f[..., 2])
    for lo_q, hi_q in [(0, .05), (.05, .15), (.15, 1)]:
        m = (mixed >= lo_q) & (mixed < hi_q)
        d = res[m]
        print(f'  fxyz in [{lo_q},{hi_q}): n {d.size} max {d.max(initial=0):.3e} rms {(np.sqrt((d * d).mean()) if d.size else 0):.3e}')
    # Signed residual and exact grid matches: a truncating filter would bias
    # the sign, and an fp16 (or fixed mantissa) result would land exactly on
    # that grid for most components.
    signed = (got - ref)
    print(f'signed residual: mean {signed.mean():.3e}, positive {np.mean(signed > 0):.3f}, zero {np.mean(signed == 0):.3f}')
    for bits in [10, 11, 12, 13]:
        u = ref.astype(np.float32).view(np.uint32)
        shift = 23 - bits
        grid = ((u >> shift) << shift).view(np.float32).astype(np.float64)
        print(f'  exact match with {bits:2d}-bit mantissa grid: {np.mean(grid == got):.3f}')
    r16 = np.float16(ref).astype(np.float64)
    print(f'  exact match with fp16 rounding: {np.mean(r16 == got):.3f}')
    # Reference independent: is the GPU output itself on the fp16 grid?
    on_grid = np.float16(got).astype(np.float64) == got
    print(f'  GPU output on the fp16 grid: {on_grid.mean():.3f}')
    for bits in [11, 12, 13]:
        u = got.astype(np.float32).view(np.uint32)
        shift = 23 - bits
        grid = ((u >> shift) << shift).view(np.float32).astype(np.float64)
        print(f'  GPU output on the {bits:2d}-bit mantissa grid: {np.mean(grid == got):.3f}')


def value_precision(folder=None, stride=8):
    """Quantize the table values instead of the weights.

    The residual is flat across the in-cell position, which points away from
    an interpolation artifact and towards the precision of the values the
    filter works on. Sweep a fixed point quantization of the texel values and
    keep the precision whose model is closest to the GPU output.
    """
    folder = folder or next(iter(sorted(DUMP.glob('measure-*'))), None)
    path = folder / '3840x2160' if folder else None
    if not path or not (path / 'grade.bin').exists():
        print('value precision: no 4K dump, skipped')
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
    offsets = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0), (0, 0, 1), (1, 0, 1), (0, 1, 1), (1, 1, 1)]
    corners = np.stack([table[np.minimum(lo[..., 2] + k, SIZE - 1), np.minimum(lo[..., 1] + j, SIZE - 1),
                              np.minimum(lo[..., 0] + i, SIZE - 1), :3] for i, j, k in offsets])

    def combine(cn):
        fx, fy, fz = f[..., 0, None], f[..., 1, None], f[..., 2, None]
        c00 = cn[0] + (cn[1] - cn[0]) * fx
        c10 = cn[2] + (cn[3] - cn[2]) * fx
        c01 = cn[4] + (cn[5] - cn[4]) * fx
        c11 = cn[6] + (cn[7] - cn[6]) * fx
        return (c00 + (c10 - c00) * fy) + ((c01 + (c11 - c01) * fy) - (c00 + (c10 - c00) * fy)) * fz

    for m in range(8, 18):
        q = np.round(corners * (1 << m)) / (1 << m)
        d = np.abs(combine(q) - got)
        print(f'value fixed point {m:2d} bits: max {d.max():.3e} rms {np.sqrt((d * d).mean()):.3e}')


def grid_family(folder=None, stride=8):
    """Does the fp16 grid property generalise across the sampled dumps?

    lut16, lut8 and accum end in a hardware sample, lutrev ends in arithmetic
    after the sample, grade has no sample at all. Then the one-ulp mismatch of
    lut16 against fp16(exact) is characterised by axis fraction and magnitude.
    """
    folder = folder or next(iter(sorted(DUMP.glob('measure-*'))), None)
    path = folder / '3840x2160' if folder else None
    if not path or not (path / 'grade.bin').exists():
        print('grid family: no 4K dump, skipped')
        return
    w, h = 3840, 2160

    def surf(name):
        return np.memmap(path / f'{name}.bin', dtype='<f4', mode='r', shape=(h, w, 4))[::stride, ::stride]

    print('fraction of the RGB output exactly representable in fp16:')
    for name in ['grade', 'lut16', 'lut8', 'lutrev', 'accum']:
        a = surf(name)[..., :3].astype(np.float64)
        print(f'  {name:7s} {np.mean(np.float16(a).astype(np.float64) == a):.3f}')
    # One-ulp mismatch of lut16 against fp16(exact), by axis fraction and value.
    c = surf('grade')[..., :3].astype(np.float64)
    got = surf('lut16')[..., :3].astype(np.float64)
    half = np.fromfile(path / 'table16.bin', dtype=np.uint16).view(np.float16).astype(np.float64)
    table = half.reshape(SIZE, SIZE, SIZE, 4)
    t = np.clip(c, 0, 1) * (SIZE - 1)
    lo = np.floor(t).astype(np.int64)
    hi = np.minimum(lo + 1, SIZE - 1)
    f = t - lo

    def at(x, y, z):
        return table[z, y, x, :3]

    def mix(a, b, w):
        return a + (b - a) * w[..., None]

    x0, y0, z0 = lo[..., 0], lo[..., 1], lo[..., 2]
    x1, y1, z1 = hi[..., 0], hi[..., 1], hi[..., 2]
    c00 = mix(at(x0, y0, z0), at(x1, y0, z0), f[..., 0])
    c10 = mix(at(x0, y1, z0), at(x1, y1, z0), f[..., 0])
    c01 = mix(at(x0, y0, z1), at(x1, y0, z1), f[..., 0])
    c11 = mix(at(x0, y1, z1), at(x1, y1, z1), f[..., 0])
    ref = mix(mix(c00, c10, f[..., 1]), mix(c01, c11, f[..., 1]), f[..., 2])
    mismatch = (np.float16(ref).astype(np.float64) != got)
    names = 'xyz'
    print('one-ulp mismatch rate by axis fraction (8 bins):')
    for axis in range(3):
        bins = np.clip((f[..., axis] * 8).astype(np.int64), 0, 7)
        row = [f'{mismatch[bins == b].mean():.2f}' if np.any(bins == b) else 'n/a' for b in range(8)]
        print(f'  {names[axis]}: ' + ' '.join(row))
    mag = np.abs(ref)
    edges = [0, .125, .25, .5, 1]
    row = []
    for a, b in zip(edges[:-1], edges[1:]):
        m = (mag >= a) & (mag < b)
        row.append(f'[{a},{b}):{mismatch[m].mean():.2f}' if m.any() else f'[{a},{b}):n/a')
    print('one-ulp mismatch rate by |value|: ' + '  '.join(row))


def p5c_direction(folder=None, stride=8):
    """Separate the pre-rounding offset by predicting the mismatch direction.

    The output G is fp16(y), so the mismatch against fp16(R) means y differs
    from R by enough to cross a rounding boundary. A model that reproduces the
    direction of (G - R) at those points explains the offset, even when its
    own max error is not smaller. E|delta| per magnitude bin follows from the
    mismatch rate times the fp16 ulp.
    """
    folder = folder or next(iter(sorted(DUMP.glob('measure-*'))), None)
    path = folder / '3840x2160' if folder else None
    if not path or not (path / 'grade.bin').exists():
        print('P5c: no 4K dump, skipped')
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
    offsets = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0), (0, 0, 1), (1, 0, 1), (0, 1, 1), (1, 1, 1)]
    corners = np.stack([table[np.minimum(lo[..., 2] + k, SIZE - 1), np.minimum(lo[..., 1] + j, SIZE - 1),
                              np.minimum(lo[..., 0] + i, SIZE - 1), :3] for i, j, k in offsets])

    def combine(cn, frac, half_steps=False, order=(0, 1, 2), acc_bits=None):
        cn = list(cn)
        index = {o: p for p, o in enumerate(offsets)}
        for axis in order:
            for o in list(index):
                if o[axis]:
                    continue
                other = tuple(1 if d == axis else o[d] for d in range(3))
                a, b = cn[index[o]], cn[index[other]]
                r = a + (b - a) * frac[..., axis, None]
                if half_steps:
                    r = np.float16(r).astype(np.float64)
                if acc_bits:
                    r = np.round(r * (1 << acc_bits)) / (1 << acc_bits)
                cn[index[o]] = r
        return cn[index[(0, 0, 0)]]

    ref = combine(corners, f)
    mismatch = np.float16(ref).astype(np.float64) != got
    print(f'P5c: mismatch fraction {mismatch.mean():.3f}')
    models = {}
    for bits in range(6, 13):
        models[f'weights {bits}bit'] = (np.round(f * (1 << bits)) / (1 << bits), False, (0, 1, 2))
    models['weights 8bit trunc'] = (np.floor(f * 256) / 256, False, (0, 1, 2))
    models['half steps'] = (f, True, (0, 1, 2))
    models['half steps order zyx'] = (f, True, (2, 1, 0))
    for name, (frac, half_steps, order) in models.items():
        m = combine(corners, frac, half_steps, order)
        agree = np.mean(np.sign(m - ref)[mismatch] == np.sign(got - ref)[mismatch])
        match = np.mean(np.float16(m).astype(np.float64) == got)
        print(f'  {name:22s} fp16 match {match:.3f}, direction agreement {agree:.3f}')
    # Independently rounded w0 and w1 (their sum is not exactly 1).
    w1 = np.round(f * 256) / 256
    w0 = np.round((1 - f) * 256) / 256
    cn = list(corners)
    index = {o: p for p, o in enumerate(offsets)}
    for axis in (0, 1, 2):
        for o in list(index):
            if o[axis]:
                continue
            other = tuple(1 if d == axis else o[d] for d in range(3))
            cn[index[o]] = cn[index[o]] * w0[..., axis, None] + cn[index[other]] * w1[..., axis, None]
    m = cn[index[(0, 0, 0)]]
    print(f'  {"weights 8bit independent":22s} fp16 match {np.mean(np.float16(m).astype(np.float64) == got):.3f}')
    # Internal fixed point accumulator: quantize once at the end or after each
    # lerp, and see whether any width closes the remaining 8%.
    weights8 = np.round(f * 256) / 256
    y8 = combine(corners, weights8)
    print('accumulator sweep on the 8bit weight model (fp16 match):')
    for k in range(8, 17):
        q = np.round(y8 * (1 << k)) / (1 << k)
        per = combine(corners, weights8, acc_bits=k)
        print(f'  {k:2d} bits: final {np.mean(np.float16(q).astype(np.float64) == got):.3f}, '
              f'per lerp {np.mean(np.float16(per).astype(np.float64) == got):.3f}')
    for m in range(8, 17):
        qc = np.round(corners * (1 << m)) / (1 << m)
        q = combine(qc, weights8)
        print(f'  value {m:2d} bits + weights 8bit: fp16 match {np.mean(np.float16(q).astype(np.float64) == got):.3f}')
    # P5d: axis-wise weight bits and the fp16 rounding mode.
    def to_half_mode(v, mode):
        u = v.astype(np.float32).view(np.uint32)
        sign = (u >> 31) & 1
        exp = ((u >> 23) & 0xff).astype(np.int64)
        mant = (u & 0x7fffff).astype(np.int64)
        e = exp - 127 + 15
        keep = mant >> 13
        rem = mant & 0x1fff
        if mode == 'rne':
            inc = (rem > 0x1000) | ((rem == 0x1000) & ((keep & 1) == 1))
        elif mode == 'rna':
            inc = rem >= 0x1000
        else:
            inc = np.zeros_like(rem, bool)
        out = (sign << 15) | (np.clip(e, 0, 30) << 10) | keep
        out = out + np.where((e > 0) & (e < 31), inc.astype(np.int64), 0)
        h = out.astype(np.uint16).view(np.float16)
        return np.where(e <= 0, np.float16(0), h)
    print('axis-wise weight bits (x,y,z) with fp16 RNE output:')
    best = None
    for bx in (7, 8, 9):
        row = []
        for by in (7, 8, 9):
            for bz in (7, 8, 9):
                ff = np.stack([np.round(f[..., 0] * (1 << bx)) / (1 << bx),
                               np.round(f[..., 1] * (1 << by)) / (1 << by),
                               np.round(f[..., 2] * (1 << bz)) / (1 << bz)], -1)
                m = combine(corners, ff)
                match = np.mean(np.float16(m).astype(np.float64) == got)
                row.append(f'{bx}{by}{bz}:{match:.3f}')
                if best is None or match > best[0]:
                    best = (match, (bx, by, bz))
        print('  ' + ' '.join(row))
    print(f'  best {best[1]} {best[0]:.3f}')
    ff8 = np.round(f * 256) / 256
    m8 = combine(corners, ff8)
    for mode in ('rne', 'rna', 'rz'):
        print(f'  fp16 mode {mode}: match {np.mean(to_half_mode(m8, mode) == got):.3f}')
    # E|delta| per magnitude bin: mismatch rate times the fp16 ulp of R.
    _, e = np.frexp(np.abs(ref))
    ulp = 2.0 ** (e - 11)
    mag = np.abs(ref)
    edges = [0, .125, .25, .5, 1]
    for a, b in zip(edges[:-1], edges[1:]):
        m = (mag >= a) & (mag < b)
        if not m.any():
            continue
        print(f'  |value| in [{a},{b}): mismatch {mismatch[m].mean():.2f}, '
              f'mean ulp {ulp[m].mean():.2e}, E|delta| ~ {mismatch[m].mean() * ulp[m].mean():.2e}')


def error_budget(folder=None, stride=8):
    """Does the end-to-end error equal the table error plus the filter error?

    Components, all against the continuous LUT function:
      table  = fp64 trilinear of the 16F table - truth
      filter = GPU output - fp64 trilinear
      total  = GPU output - truth
    The linear sum and the quadrature sum are compared with the measured
    total, and the correlation between the two components is reported.
    """
    folder = folder or next(iter(sorted(DUMP.glob('measure-*'))), None)
    path = folder / '3840x2160' if folder else None
    if not path or not (path / 'grade.bin').exists():
        print('error budget: no 4K dump, skipped')
        return
    w, h = 3840, 2160
    c = np.memmap(path / 'grade.bin', dtype='<f4', mode='r', shape=(h, w, 4))[::stride, ::stride, :3].astype(np.float64)
    got = np.memmap(path / 'lut16.bin', dtype='<f4', mode='r', shape=(h, w, 4))[::stride, ::stride, :3].astype(np.float64)
    half = np.fromfile(path / 'table16.bin', dtype=np.uint16).view(np.float16).astype(np.float64)
    table = half.reshape(SIZE, SIZE, SIZE, 4)
    # The shader saturates before the lookup, so the truth uses clipped input.
    cc = np.clip(c, 0, 1)
    truth = lut_continuous(cc[..., 0], cc[..., 1], cc[..., 2])
    ref = trilinear(table, c)
    e_table = ref - truth
    e_filter = got - ref
    e_total = got - truth

    def stat(e, name):
        d = np.abs(e)
        print(f'  {name:8s} max {d.max():.3e} rms {np.sqrt((d * d).mean()):.3e}')

    print('error budget (16F hardware sample against the continuous LUT):')
    stat(e_table, 'table')
    stat(e_filter, 'filter')
    stat(e_total, 'total')
    stat(e_table + e_filter, 'linear')
    stat(np.sign(e_table) * np.sqrt(e_table ** 2 + e_filter ** 2), 'quadrature')
    print(f'  correlation of the two components: {np.corrcoef(e_table.ravel(), e_filter.ravel())[0, 1]:.3f}')


def p5e_boundary(folder=None, stride=8):
    """How far is the 8-bit weight model from the fp16 rounding boundary?

    For every mismatch between fp16(model) and the GPU output, the boundary is
    the midpoint between the two fp16 values. The distance to it, in ulp and in
    absolute value, says whether a sub-ulp perturbation would explain the
    mismatch (accumulation detail) or whether the model value is far from it
    (a different weight derivation).
    """
    folder = folder or next(iter(sorted(DUMP.glob('measure-*'))), None)
    path = folder / '3840x2160' if folder else None
    if not path or not (path / 'grade.bin').exists():
        print('P5e: no 4K dump, skipped')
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
    offsets = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0), (0, 0, 1), (1, 0, 1), (0, 1, 1), (1, 1, 1)]
    corners = np.stack([table[np.minimum(lo[..., 2] + k, SIZE - 1), np.minimum(lo[..., 1] + j, SIZE - 1),
                              np.minimum(lo[..., 0] + i, SIZE - 1), :3] for i, j, k in offsets])

    def combine(cn, frac):
        cn = list(cn)
        index = {o: p for p, o in enumerate(offsets)}
        for axis in (0, 1, 2):
            for o in list(index):
                if o[axis]:
                    continue
                other = tuple(1 if d == axis else o[d] for d in range(3))
                cn[index[o]] = cn[index[o]] + (cn[index[other]] - cn[index[o]]) * frac[..., axis, None]
        return cn[index[(0, 0, 0)]]

    y8 = combine(corners, np.round(f * 256) / 256)
    y9 = combine(corners, np.round(f * 512) / 512)
    y7 = combine(corners, np.round(f * 128) / 128)
    h1 = np.float16(y8).astype(np.float64)
    mismatch = h1 != got
    mid = (h1 + got) / 2
    need = mid - y8
    _, e = np.frexp(np.abs(h1))
    ulp = 2.0 ** (e - 11)
    ratio = np.abs(need)[mismatch] / ulp[mismatch]
    print(f'P5e: mismatches {mismatch.mean():.3f}, needed perturbation:')
    for q in (50, 90, 99):
        print(f'  p{q}: {np.percentile(ratio, q):.3f} ulp, {np.percentile(np.abs(need)[mismatch], q):.2e} absolute')
    print(f'  median |y9-y8| {np.median(np.abs(y9 - y8)):.2e}, median |y7-y8| {np.median(np.abs(y7 - y8)):.2e}')
    side9 = np.sign(y9 - y8)[mismatch] == np.sign(need)[mismatch]
    print(f'  the 9-bit model moves toward the boundary in {side9.mean():.3f} of the mismatches')


def p8_family(folder=None, stride=8):
    """The same model family on the RGBA8 sampling path.

    The 16F path returns fp16 quantized values. The RGBA8 path does not, so
    this checks first whether its output sits on a fixed point grid, then
    sweeps the weight precision and the accumulator width against the fp64
    trilinear of the same table.
    """
    folder = folder or next(iter(sorted(DUMP.glob('measure-*'))), None)
    path = folder / '3840x2160' if folder else None
    if not path or not (path / 'lut8.bin').exists():
        print('P8: no 4K dump, skipped')
        return
    w, h = 3840, 2160
    c = np.memmap(path / 'grade.bin', dtype='<f4', mode='r', shape=(h, w, 4))[::stride, ::stride, :3].astype(np.float64)
    got = np.memmap(path / 'lut8.bin', dtype='<f4', mode='r', shape=(h, w, 4))[::stride, ::stride, :3].astype(np.float64)
    table = np.fromfile(path / 'table8.bin', dtype=np.uint8).astype(np.float64).reshape(SIZE, SIZE, SIZE, 4) / 255.
    t = np.clip(c, 0, 1) * (SIZE - 1)
    lo = np.floor(t).astype(np.int64)
    hi = np.minimum(lo + 1, SIZE - 1)
    f = t - lo
    offsets = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0), (0, 0, 1), (1, 0, 1), (0, 1, 1), (1, 1, 1)]
    corners = np.stack([table[np.minimum(lo[..., 2] + k, SIZE - 1), np.minimum(lo[..., 1] + j, SIZE - 1),
                              np.minimum(lo[..., 0] + i, SIZE - 1), :3] for i, j, k in offsets])

    def combine(cn, frac, acc_bits=None):
        cn = list(cn)
        index = {o: p for p, o in enumerate(offsets)}
        for axis in (0, 1, 2):
            for o in list(index):
                if o[axis]:
                    continue
                other = tuple(1 if d == axis else o[d] for d in range(3))
                r = cn[index[o]] + (cn[index[other]] - cn[index[o]]) * frac[..., axis, None]
                if acc_bits:
                    r = np.round(r * (1 << acc_bits)) / (1 << acc_bits)
                cn[index[o]] = r
        return cn[index[(0, 0, 0)]]

    ref = combine(corners, f)
    d = np.abs(ref - got)
    print(f'P8: exact fp64 trilinear vs GPU: max {d.max():.3e} rms {np.sqrt((d * d).mean()):.3e}')
    print('  output on a fixed point grid (fraction of components):')
    for m in (8, 10, 12, 14, 16, 18, 20, 24):
        q = got * (1 << m)
        print(f'    {m:2d} bits: {np.mean(q == np.round(q)):.3f}')
    print('  weight precision (max / rms):')
    best = None
    for bits in range(6, 13):
        for mode, frac in [('round', np.round(f * (1 << bits)) / (1 << bits)),
                           ('trunc', np.floor(f * (1 << bits)) / (1 << bits))]:
            e = np.abs(combine(corners, frac) - got)
            stat = (float(np.sqrt((e * e).mean())), float(e.max()))
            if best is None or stat[0] < best[0][0]:
                best = (stat, f'{bits}bit {mode}')
            print(f'    {bits:2d}bit {mode}: {stat[1]:.3e} / {stat[0]:.3e}')
    print(f'  best weights: {best[1]} rms {best[0][0]:.3e} max {best[0][1]:.3e}')
    print('  accumulator width on the exact weights (max / rms):')
    for k in (10, 12, 14, 16, 18, 20, 24):
        e = np.abs(combine(corners, f, acc_bits=k) - got)
        print(f'    {k:2d} bits: {e.max():.3e} / {np.sqrt((e * e).mean()):.3e}')
    print('  joint: 8bit round weights with an accumulator (max / rms):')
    best = None
    for k in range(10, 25, 2):
        e = np.abs(combine(corners, np.round(f * 256) / 256, acc_bits=k) - got)
        stat = (float(np.sqrt((e * e).mean())), float(e.max()))
        if best is None or stat[0] < best[0][0]:
            best = (stat, k)
        print(f'    {k:2d} bits: {stat[1]:.3e} / {stat[0]:.3e}')
    print(f'  best joint: accumulator {best[1]} bits rms {best[0][0]:.3e} max {best[0][1]:.3e}')


def p5b_design():
    """Design of the controlled LUT cases and their discriminating power.

    An impulse table (one texel set to 1, all others 0) makes the GPU output
    equal the weight of that corner. Eight impulses recover all eight weights.
    This computes how far the candidate weight models are apart, in units of
    the fp16 output ulp, to show which models the experiment can separate.
    """
    n = 4000
    i = np.arange(n)
    f = np.stack([(i * 0.6180339887) % 1, (i * 0.7548776662) % 1, (i * 0.5698402910) % 1], -1)

    def weights(bits, independent):
        w1 = np.round(f * (1 << bits)) / (1 << bits)
        w0 = np.round((1 - f) * (1 << bits)) / (1 << bits) if independent else 1 - w1
        return w0, w1

    base = weights(8, False)
    models = {f'{b}bit{" indep" if i else ""}': weights(b, i)
              for b in (7, 8, 9) for i in (False, True)}
    print('P5b design: impulse table recovers the weights directly.')
    print('  corner weight difference against the 8bit normalised model,')
    print('  median fp16 ulp (detectable if > 0.5), and the weight sum defect:')
    for name, (w0, w1) in models.items():
        if name == '8bit':
            continue
        diffs = []
        for idx in range(8):
            wt = np.ones(n)
            wb = np.ones(n)
            for axis in range(3):
                wt = wt * (w1 if (idx >> axis) & 1 else w0)[:, axis]
                wb = wb * (base[1] if (idx >> axis) & 1 else base[0])[:, axis]
            ulp = 2.0 ** (np.frexp(np.abs(wb))[1] - 11)
            diffs.append(np.abs(wt - wb) / ulp)
        d = np.concatenate(diffs)
        defect = np.abs((w0 + w1).prod(-1) - 1)
        print(f'    {name:10s} median {np.median(d):5.2f}  frac>0.5ulp {np.mean(d > 0.5):.3f}  '
              f'mean |sum-1| {defect.mean():.2e}')


def p5b_predict(folder=None, stride=8):
    """Expected outcomes of the controlled tables on the actual 4K input.

    Uses the existing grade dump as the LUT input distribution and the exact
    controlled tables implemented in probe.cpp. For each case it reports how
    often candidate weight models (7/8/9bit, fp16 output) disagree, and for
    linear/axis/constant how far the model is from the exact trilinear.
    """
    folder = folder or next(iter(sorted(DUMP.glob('measure-*'))), None)
    path = folder / '3840x2160' if folder else None
    if not path or not (path / 'grade.bin').exists():
        print('P5b predictor: no 4K dump, skipped')
        return
    w, h = 3840, 2160
    c = np.memmap(path / 'grade.bin', dtype='<f4', mode='r', shape=(h, w, 4))[::stride, ::stride, :3].astype(np.float64)
    t = np.clip(c, 0, 1) * (SIZE - 1)
    lo = np.floor(t).astype(np.int64)
    hi = np.minimum(lo + 1, SIZE - 1)
    f = t - lo
    offsets = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0), (0, 0, 1), (1, 0, 1), (0, 1, 1), (1, 1, 1)]
    index = {o: p for p, o in enumerate(offsets)}
    axis_coords = np.meshgrid(np.arange(SIZE), np.arange(SIZE), np.arange(SIZE), indexing='ij')
    zz, yy, xx = axis_coords

    def controlled_table(kind):
        tbl = np.zeros((SIZE, SIZE, SIZE, 4), np.float64)
        if kind < 8:
            ci, cj, ck = kind & 1, (kind >> 1) & 1, (kind >> 2) & 1
            mask = ((xx & 1) == ci) & ((yy & 1) == cj) & ((zz & 1) == ck)
            tbl[..., 0:3] = mask[..., None]
        elif kind == 8:
            tbl[..., 0] = xx / (SIZE - 1)
            tbl[..., 1] = yy / (SIZE - 1)
            tbl[..., 2] = zz / (SIZE - 1)
        elif kind == 9:
            tbl[..., 0:3] = 0.25
        else:
            ax = kind - 10
            u = (xx if ax == 0 else yy if ax == 1 else zz) / (SIZE - 1)
            tbl[..., 0:3] = (u * u * (3 - 2 * u))[..., None]
        tbl[..., 3] = 1.0
        # probe converts double -> float -> half before upload.
        return np.float16(tbl.astype(np.float32)).astype(np.float64)

    def corners_of(table):
        return np.stack([table[np.minimum(lo[..., 2] + k, SIZE - 1), np.minimum(lo[..., 1] + j, SIZE - 1),
                               np.minimum(lo[..., 0] + i, SIZE - 1), :3] for i, j, k in offsets])

    def combine(cn, w1):
        cn = list(cn)
        for axis in (0, 1, 2):
            for o in list(index):
                if o[axis]:
                    continue
                other = tuple(1 if d == axis else o[d] for d in range(3))
                a, b = cn[index[o]], cn[index[other]]
                cn[index[o]] = a + (b - a) * w1[..., axis, None]
        return cn[index[(0, 0, 0)]]

    def model(table, bits):
        w1 = f if bits is None else np.round(f * (1 << bits)) / (1 << bits)
        return combine(corners_of(table), w1)

    def h16(a):
        return np.float16(a).astype(np.float64)

    interior = np.mean((c > 0) & (c < 1))
    print(f'P5b predictor on 4K grade input (stride {stride}; interior {interior:.3f}):')
    print('  parity tables (8bit round weights; disagreement vs 7/9bit and fp16 exact):')
    for kind in range(8):
        tbl = controlled_table(kind)
        y7, y8, y9 = model(tbl, 7), model(tbl, 8), model(tbl, 9)
        # Exact weight of the parity-selected corner in each cell.
        bx = kind & 1 ^ (lo[..., 0] & 1)
        by = ((kind >> 1) & 1) ^ (lo[..., 1] & 1)
        bz = ((kind >> 2) & 1) ^ (lo[..., 2] & 1)
        exact = np.stack([np.where(bx, f[..., 0], 1 - f[..., 0]),
                          np.where(by, f[..., 1], 1 - f[..., 1]),
                          np.where(bz, f[..., 2], 1 - f[..., 2])], -1).prod(-1)[..., None]
        h7, h8, h9 = h16(y7), h16(y8), h16(y9)
        print(f'    par{kind}  d7-8 {np.mean(h7 != h8):.3f}  d8-9 {np.mean(h8 != h9):.3f}  '
              f'd8-exact {np.mean(h8 != h16(exact)):.3f}  nonzero {np.mean(h8 != 0):.3f}')
    tbl = controlled_table(8)
    exact_lin = np.clip(c, 0, 1)
    y7, y8, y9 = model(tbl, 7), model(tbl, 8), model(tbl, 9)
    e = np.abs(y8 - exact_lin)
    print('  linear T=(x,y,z): pre-round 8bit error max %.2e rms %.2e (bound 6.1e-05), '
          'fp16(y8)!=fp16(exact) %.3f, d7-8 %.3f d8-9 %.3f' %
          (e.max(), np.sqrt((e * e).mean()), np.mean(h16(y8) != h16(exact_lin)),
           np.mean(h16(y7) != h16(y8)), np.mean(h16(y8) != h16(y9))))
    tbl = controlled_table(9)
    y7, y8, y9 = model(tbl, 7), model(tbl, 8), model(tbl, 9)
    print('  constant 0.25: max deviation %.2e (8bit), d7-8 %.3f d8-9 %.3f' %
          (np.max(np.abs(y8 - 0.25)), np.mean(h16(y7) != h16(y8)), np.mean(h16(y8) != h16(y9))))
    for kind, name in ((10, 'axisx'), (11, 'axisy'), (12, 'axisz')):
        tbl = controlled_table(kind)
        ref = h16(model(tbl, None))
        y7, y8, y9 = model(tbl, 7), model(tbl, 8), model(tbl, 9)
        print(f'  {name}: d7-8 {np.mean(h16(y7) != h16(y8)):.3f}  d8-9 {np.mean(h16(y8) != h16(y9)):.3f}  '
              f'd8-exact {np.mean(h16(y8) != ref):.3f}')


def _p5b_recover(folder=None, stride=4):
    """Load a controlled dump and recover the eight integer sampler weights.

    Returns (folder, grade, c, clip, lo, f, K, grid_ok, sums_ok) or None when
    the dump is missing. K[i, j, l] is the weight times 256 of corner (i, j, l)
    along (x, y, z); axes are (x, y, z, row, col).
    """
    root = DUMP
    if folder is None:
        dirs = sorted(root.glob('controlled-*'))
        folder = dirs[-1] if dirs else None
    folder = Path(folder) if folder else None
    if not folder or not (folder / 'par0' / 'ctl_par0.bin').exists():
        return None
    size = SIZE
    h, w = 2160, 3840
    grade = np.memmap(folder / 'par0' / 'grade.bin', dtype='<f4', mode='r', shape=(h, w, 4))
    c = grade[::stride, ::stride, :3].astype(np.float64)
    clip = np.clip(c, 0, 1)
    t = clip * (size - 1)
    lo = np.floor(t).astype(np.int64)
    f = t - lo
    par_out = []
    grid_ok = True
    sums_ok = True
    for k in range(8):
        d = folder / f'par{k}'
        full = np.memmap(d / f'ctl_par{k}.bin', dtype='<f4', mode='r', shape=(h, w, 4))
        got = full[::stride, ::stride, :3].astype(np.float64)
        par_out.append(got)
        grid_ok = grid_ok and bool(np.array_equal(got * 256.0, np.round(got * 256.0)))
        if k == 7:
            sums_ok = bool(np.allclose(sum(par_out), 1.0, rtol=0, atol=1e-7))
    K = np.zeros((2, 2, 2) + f.shape[:2], dtype=np.int16)
    for k in range(8):
        ci, cj, ck = k & 1, (k >> 1) & 1, (k >> 2) & 1
        i = ci ^ (lo[..., 0] & 1)
        j = cj ^ (lo[..., 1] & 1)
        l = ck ^ (lo[..., 2] & 1)
        for ii in range(2):
            for jj in range(2):
                for ll in range(2):
                    m = (i == ii) & (j == jj) & (l == ll)
                    vals = np.rint(par_out[k][..., 0] * 256.0).astype(np.int16)
                    K[ii, jj, ll] = np.where(m, vals, K[ii, jj, ll])
    return folder, grade, c, clip, lo, f, K, grid_ok, sums_ok


def p5b_eval(folder=None, stride=4):
    """Evaluate the P5b controlled LUT dumps against the measured weight model.

    The parity tables recover the eight integer weights K/256 that the 16F
    sampler applies at every pixel (K in 0..256, sum exactly 256). This
    function checks that reconstruction and tests it on the remaining tables:
    the weighted sum of the eight half corners must reproduce linear, the
    three axes, constant, and the ordinary film16 LUT. Output conversion is
    fp16 with ties toward +infinity (hardware does not use numpy's RNE at
    exact midpoints). The older axis-quantized product model is printed for
    comparison on film16.
    """
    rec = _p5b_recover(folder, stride)
    if rec is None:
        print('P5b eval: no controlled dump, skipped')
        return
    folder, grade, c, clip, lo, f, K, grid_ok, sums_ok = rec
    root = DUMP
    size = SIZE
    h, w = 2160, 3840
    offsets = [(i, j, l) for i in range(2) for j in range(2) for l in range(2)]
    index = {o: p for p, o in enumerate(offsets)}
    ksum_ok = bool(np.all(K.sum(axis=(0, 1, 2)) == 256))

    def h16(a):
        return np.float16(a).astype(np.float64)

    def h16_ties_up(a):
        x = np.asarray(a, dtype=np.float64)
        hhalf = np.float16(x)
        hf = hhalf.astype(np.float64)
        hup = np.nextafter(hhalf, np.float16(np.inf)).astype(np.float64)
        tie = (x == 0.5 * (hf + hup)) & (x > hf)
        return np.where(tie, hup, hf)

    def nearest_corner_values(table):
        return [table[np.minimum(lo[..., 2] + l, size - 1),
                      np.minimum(lo[..., 1] + j, size - 1),
                      np.minimum(lo[..., 0] + i, size - 1), :3]
                for i, j, l in offsets]

    def weighted_k(table):
        out = np.zeros_like(c)
        for p, (i, j, l) in enumerate(offsets):
            cv = table[np.minimum(lo[..., 2] + l, size - 1),
                       np.minimum(lo[..., 1] + j, size - 1),
                       np.minimum(lo[..., 0] + i, size - 1), :3]
            out += (K[i, j, l].astype(np.float64) / 256.0)[..., None] * cv
        return out

    def old_axis_product(table, bits=8):
        # Earlier model: independent rounded axis weights multiplied out,
        # accumulated in double, converted with RNE fp16.
        w1 = np.round(f * (1 << bits)) / (1 << bits)
        cn = nearest_corner_values(table)
        cn = [v.astype(np.float64) for v in cn]
        for axis in (0, 1, 2):
            for o in list(index):
                if o[axis]:
                    continue
                other = tuple(1 if d == axis else o[d] for d in range(3))
                a, b = cn[index[o]], cn[index[other]]
                cn[index[o]] = a + (b - a) * w1[..., axis, None]
        return cn[index[(0, 0, 0)]]

    print(f'P5b controlled experiments: {folder.name} (stride {stride})')
    print(f'  parity outputs on 1/256 grid exactly: {grid_ok}; sum of 8 weights == 1: {sums_ok}; '
          f'K sum == 256: {ksum_ok}; K range {int(K.min())}..{int(K.max())}')
    cases = ['linear', 'constant', 'axisx', 'axisy', 'axisz']
    for name in cases:
        d = folder / name
        got_full = np.memmap(d / f'ctl_{name}.bin', dtype='<f4', mode='r', shape=(h, w, 4))
        alpha_ok = bool(np.array_equal(grade[..., 3], got_full[..., 3]))
        nonfinite = int((~np.isfinite(got_full)).sum())
        got = got_full[::stride, ::stride, :3].astype(np.float64)
        raw = np.fromfile(d / f'ctl_{name}_table16.bin', dtype=np.uint16)
        table = raw.view(np.float16).astype(np.float64).reshape(size, size, size, 4)
        out = weighted_k(table)
        hp = h16_ties_up(out)
        old = h16(old_axis_product(table, 8))
        extra = ''
        if name == 'constant':
            extra = f' max|got-0.25| {np.max(np.abs(got - 0.25)):.3e}'
        elif name == 'linear':
            extra = f' exact fp16(clip) {np.mean(h16(clip) == got):.3f}'
        print(f'  {name:8s} K-weighted ties-up match {np.mean(hp == got):.6f} '
              f'(residual {int((hp != got).sum())}); RNE {np.mean(h16(out) == got):.6f}; '
              f'old axis-q8 product RNE {np.mean(old == got):.6f}; '
              f'alpha {alpha_ok} nonfinite {nonfinite}{extra}')

    # Evaluate the ordinary film16 table and its existing 4K dump with the
    # reconstructed weights. Find the measurement dump with the same input.
    film_dir = None
    for cand in sorted(root.glob('measure-*')):
        p = cand / f'{w}x{h}'
        if (p / 'lut16.bin').exists() and (p / 'table16.bin').exists() and (p / 'grade.bin').exists():
            film_dir = p
            break
    if film_dir:
        got_full = np.memmap(film_dir / 'lut16.bin', dtype='<f4', mode='r', shape=(h, w, 4))
        alpha_ok = bool(np.array_equal(grade[..., 3], got_full[..., 3]))
        nonfinite = int((~np.isfinite(got_full)).sum())
        got = got_full[::stride, ::stride, :3].astype(np.float64)
        raw = np.fromfile(film_dir / 'table16.bin', dtype=np.uint16)
        table = raw.view(np.float16).astype(np.float64).reshape(size, size, size, 4)
        out = weighted_k(table)
        rne = h16(out)
        hp = h16_ties_up(out)
        old = h16(old_axis_product(table, 8))
        tie_frac = float(np.mean(rne != hp))
        print(f'  film16   K-weighted ties-up match {np.mean(hp == got):.6f} pixel-all '
              f'{np.mean((hp == got).all(-1)):.6f} (residual {int((hp != got).sum())}); '
              f'RNE {np.mean(rne == got):.6f}; exact-midpoint frac {tie_frac:.4f}; '
              f'old axis-q8 product RNE {np.mean(old == got):.6f}; '
              f'alpha {alpha_ok} nonfinite {nonfinite}')


def p5b_weights(folder=None, stride=8):
    """Check the structure of the recovered 16F sampler weights.

    Established from the parity dumps: every corner weight is K/256 with
    integer K and the eight K sum to 256. The x-z table C = sum_y K satisfies
    the balanced bilinear rule built from its own margins kx, kz. Margins are
    then compared with a fixed-point model of the sampler coordinate:
    uvw = (clip(c)*(n-1)+0.5)/n evaluated in fp32, truncated to 21 fractional
    bits, converted back to a texel coordinate, and rounded to 8-bit axis
    weights. The y weight is not directly observable, so the y split is
    checked against q_y and the interval q_y-1..q_y, and the full corner set
    against a z-x-y rounding tree.
    """
    rec = _p5b_recover(folder, stride)
    if rec is None:
        print('P5b weights: no controlled dump, skipped')
        return
    folder, grade, c, clip, lo, f, K, grid_ok, sums_ok = rec
    K = K.astype(np.int64)
    size = SIZE
    interior = (clip[..., 0] > 0) & (clip[..., 0] < 1) & (clip[..., 1] > 0) & \
               (clip[..., 1] < 1) & (clip[..., 2] > 0) & (clip[..., 2] < 1)
    ksum_ok = bool(np.all(K.sum(axis=(0, 1, 2)) == 256))

    def qh(n, bias=128):
        return (n + bias) // 256

    C = K.sum(axis=1)  # axes (x, z, row, col)
    kx = C.sum(axis=1)[1]
    kz = C.sum(axis=0)[1]
    c11 = qh(kx * kz)
    Cpred = np.array([[256 - kx - kz + c11, kz - c11], [kx - c11, c11]])
    balanced_mis = int((Cpred != C).sum())

    # Fixed-point sampler coordinate model.
    uvw = ((clip.astype(np.float32) * np.float32(size - 1) + np.float32(0.5)) /
           np.float32(size)).astype(np.float32).astype(np.float64)
    scale = float(1 << 21)
    q = np.floor(uvw * scale)
    t = q * (size / scale) - 0.5
    ih = np.floor(t).astype(np.int64)
    fr = t - ih
    qa = []
    wa = []
    for axis in range(3):
        w1 = np.where(lo[..., axis] + 1 == ih[..., axis], 1.0 - fr[..., axis],
                      np.where(lo[..., axis] + 1 == ih[..., axis] + 1, fr[..., axis], 0.0)) * 256.0
        wa.append(np.clip(w1, 0, 256))
        qa.append(np.floor(wa[-1] + 0.5).astype(np.int64))
    qx, qy, qz = qa
    ideal = np.clip(np.rint((clip * (size - 1) - lo) * 256), 0, 256).astype(np.int64)
    cell_shift = [int((ih[..., a] != lo[..., a])[interior].sum()) for a in range(3)]
    cq11 = qh(qx * qz)
    cq10 = qh(qx * (256 - qz))
    Cq = np.array([[256 - qz - cq10, qz - cq11], [cq10, cq11]])
    cq_mis = int(((Cq != C).any(axis=(0, 1)) & interior).sum())

    lines = [
        f'P5b weight structure: {folder.name} (stride {stride})',
        f'  K integer grid: {grid_ok}; sum of 8 == 256: {sums_ok and ksum_ok}; '
        f'range {int(K.min())}..{int(K.max())}',
        f'  C=sum_y K balanced from its own margins: {balanced_mis == 0} '
        f'({balanced_mis} mismatches); sum C == 256: '
        f'{bool(np.all(C.sum(axis=(0, 1)) == 256))}',
        f'  margins vs round(ideal frac): kx {np.mean(kx == ideal[..., 0]):.6f} '
        f'kz {np.mean(kz == ideal[..., 2]):.6f}',
        f'  fixed-point uvw 21bit floor: C from qx,qz {cq_mis} interior pixels; '
        f'kz vs qz {np.mean((qz == kz)[interior]):.6f}; interior cell shifts x/y/z {cell_shift}',
    ]
    for bias in (127, 128):
        pred1 = (C * qy[None, None] + bias) // 256
        mis = (pred1 != K[:, 1]) & interior[None, None]
        lines.append(f'  y split K1=round(C*qy) bias {bias}: '
                     f'{int((mis.any(axis=(0, 1)) & interior).sum()) / int(interior.sum()):.6f} '
                     f'of interior pixels')
    ok = np.zeros(C.shape[2:], dtype=bool)
    for off in (-1, 0):
        qq = np.clip(qy + off, 0, 256)
        for bias in (127, 128):
            ok |= (((C * qq[None, None] + bias) // 256) == K[:, 1]).all(axis=(0, 1))
    lines.append(f'  y split consistent with qy-1..qy: miss '
                 f'{int((~ok & interior).sum()) / int(interior.sum()):.6f} of interior pixels')
    # Interval of a real y weight q with K1 = round(C*q/256) (half-up).
    cf = C.reshape(4, -1).astype(np.float64)
    kf = K[:, 1].reshape(4, -1).astype(np.float64)
    qlo = np.zeros(cf.shape[1])
    qhi = np.full(cf.shape[1], 256.0)
    for i in range(4):
        pos = cf[i] > 0
        lo_i = np.where(kf[i] > 0, (kf[i] - 0.5) * 256 / np.maximum(cf[i], 1e-9), 0.0)
        hi_i = (kf[i] + 0.5) * 256 / np.maximum(cf[i], 1e-9)
        qlo = np.where(pos, np.maximum(qlo, lo_i), qlo)
        qhi = np.where(pos, np.minimum(qhi, hi_i), qhi)
    qok = (qlo < qhi).reshape(interior.shape)
    lines.append(f'  y weight: some real q fits a half-up product at '
                 f'{np.mean(qok[interior]):.6f} of interior pixels')
    ygrid = []
    for bits in range(8, 17):
        step = 2.0 ** -(bits - 8)
        fits = (np.ceil(qlo / step) * step < qhi) & (qlo < qhi)
        ygrid.append(f'{bits}:{np.mean(fits[interior.ravel()]):.4f}')
    lines.append('  y weight grid (bits: interior coverage) ' + ' '.join(ygrid))
    bad = ~qok & interior
    if bad.any():
        for ax, nm in enumerate('xyz'):
            vv, cn = np.unique(clip[..., ax][bad], return_counts=True)
            top = np.argsort(cn)[::-1][:3]
            lines.append(f'  no-q pixels c_{nm}: {len(vv)} unique, '
                         f'{vv.min():.4f}..{vv.max():.4f}, top ' +
                         ' '.join(f'{vv[t]:.6f}:{cn[t]}' for t in top))
        shift = ((ih[..., 0] != lo[..., 0]) | (ih[..., 1] != lo[..., 1]) |
                 (ih[..., 2] != lo[..., 2]))
        trip = len(set(zip(clip[..., 0][bad].tolist(), clip[..., 1][bad].tolist(),
                           clip[..., 2][bad].tolist())))
        lines.append(f'  no-q pixels: {int(bad.sum())}; with a cell shift '
                     f'{int((bad & shift).sum())}; unique c triples {trip}')

    # Largest-remainder normalisation of the eight real axis products.
    prod = np.empty((2, 2, 2) + C.shape[2:])
    for i in (0, 1):
        for j in (0, 1):
            for l in (0, 1):
                prod[i, j, l] = ((wa[0] if i else 256 - wa[0]) *
                                 (wa[1] if j else 256 - wa[1]) *
                                 (wa[2] if l else 256 - wa[2]) / 65536.0)
    base = np.floor(prod).astype(np.int64)
    rem = (prod - base).reshape(8, -1)
    deficit = (256 - base.sum(axis=(0, 1, 2))).reshape(-1)
    order = np.argsort(-rem, axis=0, kind='stable')
    rank = np.empty_like(order)
    np.put_along_axis(rank, order, np.arange(8)[:, None], axis=0)
    lr = base.reshape(8, -1) + (rank < deficit[None, :])
    lr_mis = int((lr != K.reshape(8, -1)).any(axis=0).reshape(interior.shape)[interior].sum())
    lines.append(f'  largest-remainder 8-corner normalisation: {lr_mis} interior pixels mismatch')
    Kp = np.zeros_like(K)
    for l, wz in ((1, qz), (0, 256 - qz)):
        hx = (wz * qx + 128) // 256
        for i, wxs in ((1, hx), (0, wz - hx)):
            hy = (wxs * qy + 127) // 256
            Kp[i, 1, l] = hy
            Kp[i, 0, l] = wxs - hy
    mis = (Kp != K) & interior[None, None, None]
    lines.append(f'  hierarchical z-x-y prediction: '
                 f'{int((mis.any(axis=(0, 1, 2)) & interior).sum()) / int(interior.sum()):.6f} '
                 f'of interior pixels; sum K == 256: {bool(np.all(Kp.sum(axis=(0, 1, 2)) == 256))}')
    print('\n'.join(lines))


def signed_lerp_scan(stride=8, step=3):
    """Signed lerp network models: 6 orders x 7 rounding rules x 4 widths.

    A hardware lerp computes a + round((b - a) * q / 256). With signed
    differences the rounding rule (half-up, half-down, half-away, half-zero,
    half-even, trunc, floor) and the accumulator width change which integer
    corner weights come out. The parity tables give K; this scans the family
    and prints the best agreement. The q axes use the 21-bit fixed-point model.
    """
    rec = _p5b_recover(None, stride)
    if rec is None:
        print('P5b signed lerp: no controlled dump, skipped')
        return
    folder, grade, c, clip, lo, f, K, grid_ok, sums_ok = rec
    K = K.astype(np.int64)
    hh, ww = K.shape[3:]
    interior = (clip[..., 0] > 0) & (clip[..., 0] < 1) & (clip[..., 1] > 0) & \
               (clip[..., 1] < 1) & (clip[..., 2] > 0) & (clip[..., 2] < 1)
    size = SIZE
    uvw = ((clip.astype(np.float32) * np.float32(size - 1) + np.float32(0.5)) /
           np.float32(size)).astype(np.float32).astype(np.float64)
    scale = float(1 << 21)
    Q = np.floor(uvw * scale)
    T = Q * (size / scale) - 0.5
    ih = np.floor(T).astype(np.int64)
    fr = T - ih

    def axis_w(axis):
        w1 = np.where(lo[..., axis] + 1 == ih[..., axis], 1.0 - fr[..., axis],
                      np.where(lo[..., axis] + 1 == ih[..., axis] + 1, fr[..., axis], 0.0)) * 256.0
        return np.floor(np.clip(w1, 0, 256) + 0.5).astype(np.int64)
    q = [axis_w(a) for a in range(3)]

    sub = (slice(None, None, step), slice(None, None, step))
    mask = interior[sub]
    P = int(mask.sum())
    qs = [q[a][sub][mask] for a in range(3)]
    Kf = K.reshape(8, hh, ww).transpose(1, 2, 0)[sub][mask].T

    def rdiv(d, den, rule):
        if rule == 'half_up':
            return (d + den // 2) // den
        if rule == 'half_down':
            return -((-d + den // 2) // den)
        if rule == 'floor':
            return d // den
        if rule == 'trunc':
            return np.trunc(d / den).astype(np.int64)
        if rule == 'half_away':
            return np.sign(d) * ((np.abs(d) + den // 2) // den)
        if rule == 'half_zero':
            return np.sign(d) * ((np.abs(d) + (den // 2 - 1)) // den)
        base = d // den
        rem = d - base * den
        return base + ((rem > den // 2) | ((rem == den // 2) & (base % 2 == 1)))

    rules = ['half_up', 'half_down', 'floor', 'trunc', 'half_away', 'half_zero', 'half_even']
    results = []
    for F in (0, 4, 8, 16):
        S = 1 << F
        for order in ((0, 1, 2), (0, 2, 1), (1, 0, 2), (1, 2, 0), (2, 0, 1), (2, 1, 0)):
            for rule in rules:
                V = np.zeros((8, 2, 2, 2, P), dtype=np.int64)
                for b in range(8):
                    V[b, (b >> 2) & 1, (b >> 1) & 1, b & 1] = 256 * S
                done = set()
                for ax in order:
                    def sel(val):
                        ind = [slice(None)]
                        for a in range(3):
                            ind.append(val if a == ax else (0 if a in done else slice(None)))
                        return tuple(ind + [slice(None)])
                    A = V[sel(0)]
                    B = V[sel(1)]
                    V[sel(0)] = A + rdiv((B - A) * qs[ax][None], 256, rule)
                    done.add(ax)
                mis = rdiv(V[:, 0, 0, 0], S, 'half_up') != Kf
                results.append((int(mis.any(axis=0).sum()), int(mis.sum()), F, order, rule))
    results.sort()
    print(f'P5b signed lerp network scan ({P} pixels; 6 orders x 7 rules x 4 widths):')
    for m, bits, F, order, rule in results[:5]:
        print(f'  order {order} rule {rule:9s} width F={F:2d}: {m}/{P} pixels, {bits} corner bits')
    print(f'  best mismatch rate {results[0][0] / P:.4f}; no model is exact')


def p5b_full(folder=None, rows=128):
    """Full-resolution residual counts for the controlled 16F LUT dumps.

    p5b_eval uses a stride; this walks the 4K dump in row strips so every
    pixel is checked while memory stays O(rows * width). The parity outputs
    recover K, then each controlled table and the ordinary film16 table are
    evaluated with the fp16 ties-up conversion.
    """
    root = DUMP
    if folder is None:
        dirs = sorted(root.glob('controlled-*'))
        folder = dirs[-1] if dirs else None
    folder = Path(folder) if folder else None
    if not folder or not (folder / 'par0' / 'ctl_par0.bin').exists():
        print('P5b full: no controlled dump, skipped')
        return
    h, w = 2160, 3840
    size = SIZE
    offsets = [(i, j, l) for i in range(2) for j in range(2) for l in range(2)]
    grade = np.memmap(folder / 'par0' / 'grade.bin', dtype='<f4', mode='r', shape=(h, w, 4))
    par = [np.memmap(folder / f'par{k}' / f'ctl_par{k}.bin', dtype='<f4', mode='r',
                     shape=(h, w, 4)) for k in range(8)]
    cases = ['linear', 'constant', 'axisx', 'axisy', 'axisz']
    got = {n: np.memmap(folder / n / f'ctl_{n}.bin', dtype='<f4', mode='r', shape=(h, w, 4))
           for n in cases}
    tables = {}
    for n in cases:
        raw = np.fromfile(folder / n / f'ctl_{n}_table16.bin', dtype=np.uint16)
        tables[n] = raw.view(np.float16).astype(np.float64).reshape(size, size, size, 4)
    film_dir = None
    for cand in sorted(root.glob('measure-*')):
        p = cand / f'{w}x{h}'
        if (p / 'lut16.bin').exists() and (p / 'table16.bin').exists():
            film_dir = p
            break
    if film_dir is not None:
        film_lut = np.memmap(film_dir / 'lut16.bin', dtype='<f4', mode='r', shape=(h, w, 4))
        raw = np.fromfile(film_dir / 'table16.bin', dtype=np.uint16)
        film_table = raw.view(np.float16).astype(np.float64).reshape(size, size, size, 4)
    else:
        film_lut = film_table = None

    def h16_ties_up(a):
        x = np.asarray(a, dtype=np.float64)
        hhalf = np.float16(x)
        hf = hhalf.astype(np.float64)
        hup = np.nextafter(hhalf, np.float16(np.inf)).astype(np.float64)
        tie = (x == 0.5 * (hf + hup)) & (x > hf)
        return np.where(tie, hup, hf)

    def tie_info(a):
        x = np.asarray(a, dtype=np.float64)
        hh = np.float16(x)
        hf = np.where(hh.astype(np.float64) <= x, hh, np.nextafter(hh, np.float16(-np.inf)))
        hu = np.nextafter(hf, np.float16(np.inf))
        hf = hf.astype(np.float64)
        hu = hu.astype(np.float64)
        return hf, hu, x == 0.5 * (hf + hu)

    names = cases + (['film16'] if film_table is not None else [])
    resid = {n: 0 for n in names}
    maxdiff = {n: 0.0 for n in names}
    alpha_bad = 0
    nonfinite = 0
    ksum_bad = 0
    recs = []
    rec_k = []
    rec_v = []
    rec_mid = []
    ties = {n: 0 for n in names}
    tie_up = {n: 0 for n in names}
    for y0 in range(0, h, rows):
        y1 = min(h, y0 + rows)
        r = y1 - y0
        g = grade[y0:y1]
        c = g[..., :3].astype(np.float64)
        clip = np.clip(c, 0, 1)
        t = clip * (size - 1)
        lo = np.floor(t).astype(np.int64)
        f = t - lo
        K = np.zeros((2, 2, 2, r, w), dtype=np.int16)
        for k in range(8):
            out = par[k][y0:y1, :, :3].astype(np.float64)
            ci, cj, ck = k & 1, (k >> 1) & 1, (k >> 2) & 1
            i = ci ^ (lo[..., 0] & 1)
            j = cj ^ (lo[..., 1] & 1)
            l = ck ^ (lo[..., 2] & 1)
            vals = np.rint(out[..., 0] * 256.0).astype(np.int16)
            for ii in range(2):
                for jj in range(2):
                    for ll in range(2):
                        m = (i == ii) & (j == jj) & (l == ll)
                        K[ii, jj, ll] = np.where(m, vals, K[ii, jj, ll])
        ksum_bad += int((K.sum(axis=(0, 1, 2)) != 256).sum())

        def weighted(table):
            out = np.zeros((r, w, 3))
            for i, j, l in offsets:
                cv = table[np.minimum(lo[..., 2] + l, size - 1),
                           np.minimum(lo[..., 1] + j, size - 1),
                           np.minimum(lo[..., 0] + i, size - 1), :3]
                out += (K[i, j, l].astype(np.float64) / 256.0)[..., None] * cv
            return out

        for n in cases:
            gf = got[n][y0:y1]
            alpha_bad += int((gf[..., 3] != g[..., 3]).sum())
            nonfinite += int((~np.isfinite(gf)).sum())
            out = weighted(tables[n])
            hp = h16_ties_up(out)
            gv = gf[..., :3].astype(np.float64)
            resid[n] += int((hp != gv).sum())
            maxdiff[n] = max(maxdiff[n], float(np.abs(hp - gv).max()))
            _, hu, tie = tie_info(out)
            ties[n] += int(tie.sum())
            tie_up[n] += int((tie & (gv == hu)).sum())
        if film_table is not None:
            gf = film_lut[y0:y1]
            alpha_bad += int((gf[..., 3] != g[..., 3]).sum())
            nonfinite += int((~np.isfinite(gf)).sum())
            out = weighted(film_table)
            hp = h16_ties_up(out)
            gv = gf[..., :3].astype(np.float64)
            resid['film16'] += int((hp != gv).sum())
            maxdiff['film16'] = max(maxdiff['film16'], float(np.abs(hp - gv).max()))
            _, hu, tie = tie_info(out)
            ties['film16'] += int(tie.sum())
            tie_up['film16'] += int((tie & (gv == hu)).sum())
            for rr, cc, ch in np.argwhere(hp != gv):
                val = float(gv[rr, cc, ch])
                hf = float(np.float16(val))
                hu = float(np.nextafter(np.float16(val), np.float16(np.inf)))
                recs.append((ch, val, float(hp[rr, cc, ch]), hu - hf,
                             float(out[rr, cc, ch]) - 0.5 * (hf + hu),
                             float(c[rr, cc, 0]), float(c[rr, cc, 1]), float(c[rr, cc, 2]),
                             y0 + rr, cc))
                rec_k.append(K[:, :, :, rr, cc].reshape(8) / 256.0)
                rec_v.append([film_table[np.minimum(lo[rr, cc, 2] + l, size - 1),
                                        np.minimum(lo[rr, cc, 1] + j, size - 1),
                                        np.minimum(lo[rr, cc, 0] + i, size - 1), ch]
                              for i, j, l in offsets])
                rec_mid.append(0.5 * (hf + hu))
    print(f'P5b full resolution ({folder.name}, all {h}x{w} pixels):')
    print(f'  K sum != 256 pixels: {ksum_bad}; alpha changed: {alpha_bad}; nonfinite: {nonfinite}')
    for n in names:
        print(f'  {n:8s} K-weighted ties-up residual {resid[n]} components, max diff {maxdiff[n]:.3e}; '
              f'exact midpoints {ties[n]}, rounded up {tie_up[n]}')
    if recs:
        a = np.array(recs)
        ulp = a[:, 3]
        delta = a[:, 4]
        updiff = (a[:, 2] - a[:, 1]) / np.maximum(ulp, 1e-30)
        print(f'  film16 residual detail ({len(recs)} components):')
        print(f'    channels {dict(zip(*[v.tolist() for v in np.unique(a[:, 0].astype(int), return_counts=True)]))}')
        print(f'    value min/median/max {a[:, 1].min():.3e} / {np.median(a[:, 1]):.3e} / {a[:, 1].max():.3e}')
        print(f'    ulp min/median/max {ulp.min():.3e} / {np.median(ulp):.3e} / {ulp.max():.3e}')
        print(f'    predicted-got in ulp {dict(zip(*[v.tolist() for v in np.unique(np.round(updiff, 3), return_counts=True)]))}')
        print(f'    pre-round minus midpoint: min {delta.min():.3e} median {np.median(delta):.3e} '
              f'max {delta.max():.3e}; exact ties {int((delta == 0).sum())}')
        for ax, nm in enumerate('xyz'):
            print(f'    c_{nm} range {a[:, 5 + ax].min():.4f}..{a[:, 5 + ax].max():.4f}')
        rows = a[:, 8].astype(int)
        cols = a[:, 9].astype(int)
        pixels = len(set(zip(rows.tolist(), cols.tolist())))
        print(f'    unique pixels {pixels} of {len(rows)} components; '
              f'unique rows {len(np.unique(rows))}, cols {len(np.unique(cols))}')
        for nm, vv in (('row', rows), ('col', cols)):
            vals, cnts = np.unique(vv, return_counts=True)
            top = np.argsort(cnts)[::-1][:5]
            print(f'    top {nm}s ' + ' '.join(f'{int(vals[t])}:{int(cnts[t])}' for t in top))
        tiles = (rows // 64) * 100 + cols // 64
        vals, cnts = np.unique(tiles, return_counts=True)
        top = np.argsort(cnts)[::-1][:5]
        print(f'    occupied 64x64 tiles {len(vals)}; top ' +
              ' '.join(f'{int(vals[t])}:{int(cnts[t])}' for t in top))
        for ax, nm in enumerate('xyz'):
            vals, cnts = np.unique(a[:, 5 + ax], return_counts=True)
            top = np.argsort(cnts)[::-1][:3]
            print(f'    unique c_{nm} {len(vals)}; top ' +
                  ' '.join(f'{float(vals[t]):.6f}:{int(cnts[t])}' for t in top))
        trip = len(set(zip(a[:, 5].tolist(), a[:, 6].tolist(), a[:, 7].tolist())))
        print(f'    unique (c_x,c_y,c_z) triples {trip}')
        # All 8! fp32 accumulation orders on the residual terms.
        Ks = np.stack(rec_k).astype(np.float32)
        Vs = np.stack(rec_v).astype(np.float32)
        terms = (Ks * Vs).astype(np.float32)
        mid = np.array(rec_mid)
        ref = terms.astype(np.float64).sum(axis=1)
        from itertools import permutations
        perms = np.array(list(permutations(range(8))), dtype=np.int64)
        anyflip = np.zeros(terms.shape[0], dtype=bool)
        maxdev = 0.0
        for s0 in range(0, len(perms), 2000):
            pp = perms[s0:s0 + 2000]
            acc = terms[:, pp[:, 0]].copy()
            for step in range(1, 8):
                acc = (acc + terms[:, pp[:, step]]).astype(np.float32)
            maxdev = max(maxdev, float(np.abs(acc.astype(np.float64) - ref[:, None]).max()))
            anyflip |= (acc.astype(np.float64) < mid[:, None]).any(axis=1)
        print(f'    all 8! fp32 accumulation orders: max |sum-fp64| {maxdev:.3e}; '
              f'components pushed below midpoint {int(anyflip.sum())} of {terms.shape[0]} '
              f'(fp64 gap to midpoint min {delta.min():.3e})')
        # Required axis-weight correction, in 8-bit weight units.
        idx = np.array(offsets)
        fr = (a[:, 5:8] * 32.0)
        fr = (fr - np.floor(fr)) / 256.0
        G = np.zeros((terms.shape[0], 3))
        for ax in range(3):
            fac = np.where(idx[:, ax] == 1, 1.0, -1.0)
            base = np.ones((terms.shape[0], 8))
            for o in range(3):
                if o != ax:
                    base *= np.where(idx[:, o] == 1, fr[:, o][:, None], 1 - fr[:, o][:, None])
            G[:, ax] = ((fac[None, :] * base / 256.0) * Vs).sum(axis=1)
        req = -delta[:, None] / np.where(G == 0, np.nan, G)
        for ax, nm in enumerate('xyz'):
            okax = np.abs(req[:, ax]) <= 0.5
            print(f'    axis {nm}: |delta| <= 0.5 feasible for {int(okax.sum())}/{len(req)}; '
                  f'median |delta| {np.nanmedian(np.abs(req[okax, ax])):.4f} (8bit units)')
        groups = {}
        for i, t in enumerate(map(tuple, np.round(a[:, 5:8], 6))):
            groups.setdefault(t, []).append(i)
        groups = [v for v in groups.values() if len(v) > 1]
        inter_ok = 0
        for grp in groups:
            okany = False
            for ax in range(3):
                qlo_a, qhi_a = -0.5, 0.5
                for i in grp:
                    if G[i, ax] == 0:
                        continue
                    b = -delta[i] / G[i, ax]
                    if G[i, ax] < 0:
                        qlo_a = max(qlo_a, b)
                    else:
                        qhi_a = min(qhi_a, b)
                if qlo_a < qhi_a:
                    okany = True
            inter_ok += okany
        print(f'    shared-c groups with m>1: {len(groups)}; one axis correction satisfies all '
              f'members: {inter_ok}')


def p2_two_level():
    """Two-level LUT (coarse + residual): does the residual compress?

    Both levels are uniform n^3 RGBA16F tables in the hardware layout, so each
    is sampled with reference.trilinear. The coarse table holds the 33^3 LUT
    interpolated at its grid points; the residual table holds the difference
    between the 33^3 LUT and the coarse reconstruction at its grid points.
    Storage is n^3 * 8 bytes per level and each level costs one read.
    """
    pts = _sample_points()
    truth = lut_continuous(pts[..., 0], pts[..., 1], pts[..., 2])
    table = table32()[..., :3]

    def grid(k):
        u = np.arange(k) / (k - 1)
        b, g, r = np.meshgrid(u, u, u, indexing='ij')
        return np.stack([r, g, b], -1).reshape(-1, 3)

    print('P2 two-level LUT (Halton 20000, 16F storage n^3*8 B):')
    for k in (9, 16, 17, 20, 33):
        vals = trilinear(table, grid(k)).reshape(k, k, k, 3)
        e = trilinear(vals, pts) - truth
        print(f'  single n={k:2d} {k ** 3 * 8:7d} B max {np.abs(e).max():.3e} '
              f'rms {np.sqrt((e * e).mean()):.3e}')
    for kc, kr in ((15, 9), (15, 15), (17, 15), (15, 33), (9, 17), (9, 33)):
        coarse_tab = trilinear(table, grid(kc)).reshape(kc, kc, kc, 3)
        res_tab = (trilinear(table, grid(kr)).reshape(kr, kr, kr, 3) -
                   trilinear(coarse_tab, grid(kr)).reshape(kr, kr, kr, 3))
        e = trilinear(coarse_tab, pts) + trilinear(res_tab, pts) - truth
        print(f'  coarse {kc:2d} + residual {kr:2d} {kc ** 3 * 8 + kr ** 3 * 8:7d} B '
              f'max {np.abs(e).max():.3e} rms {np.sqrt((e * e).mean()):.3e}')

    def rank_energy(field, rank):
        tab = np.stack([field] * 3, -1)
        coarse = trilinear(tab, grid(15)).reshape(15, 15, 15, 3)
        res = tab - trilinear(coarse, grid(SIZE)).reshape(SIZE, SIZE, SIZE, 3)
        out = []
        for mode in range(3):
            m = np.moveaxis(res[..., 0], mode, 0).reshape(SIZE, -1)
            sv = np.linalg.svd(m, compute_uv=False)
            out.append(np.cumsum(sv ** 2)[rank - 1] / np.sum(sv ** 2))
        return min(out)

    u = np.arange(SIZE) / (SIZE - 1)
    bb, gg, rr = np.meshgrid(u, u, u, indexing='ij')

    def sm(v):
        v = np.clip(v, 0, 1)
        return np.where(v < 0.5, 2 * v * v, 1 - 2 * (1 - v) * (1 - v))

    film = lut_continuous(rr, gg, bb)[..., 0]
    generic = sm(rr) * sm(gg + 0.3 * bb) + 0.5 * sm(gg) * sm(bb)
    for rank in (1, 2, 4):
        print(f'  residual (coarse 15) rank-{rank} energy, min over modes: '
              f'film {rank_energy(film, rank):.4f}, generic {rank_energy(generic, rank):.4f}')


def p3_gather():
    """Tetrahedral corners vs Gather4: a 3D lookup needs two gathers.

    Gather4 fetches a 2x2 footprint from a 2D texture. The eight corners of a
    3D cell live in two z slices, and tetrahedral interpolation always uses
    corners from both slices (000 and 111), so one 2D gather cannot cover its
    four corners while two gathers (one per slice) can. The function counts
    the tetrahedral corners per slice and checks that the four-read result is
    numerically as good as the eight-read trilinear on the 33^3 LUT.
    """
    pts = _sample_points()
    table = table32()
    f = np.clip(pts, 0, 1) * (SIZE - 1)
    fr = f - np.floor(f)
    order = np.argsort(-fr, axis=-1)
    a1, a2 = order[..., 0], order[..., 1]
    # z of the four tetrahedral corners: 000, 111, one flip of a1, flips a1+a2.
    nz1 = 1 + (a1 == 2).astype(np.int64) + ((a1 == 2) | (a2 == 2)).astype(np.int64)
    dist = {int(v): int((nz1 == v).sum()) for v in np.unique(nz1)}
    tri = trilinear(table, pts)
    tet = tetrahedral(table, pts)
    exact = lut_continuous(pts[..., 0], pts[..., 1], pts[..., 2])
    print('P3 Gather4 for tetrahedral (3D LUT):')
    print(f'  corners in the upper z slice: {dist} (max {int(nz1.max())}; both slices always used)')
    print(f'  minimum gathers for a 3D cell: 2 (one 2x2 footprint per z slice); '
          f'Texture3D has no Gather4')
    print(f'  2 gathers return 8 texels (vs 4 manual tetrahedral loads): the saving is '
          f'instruction count, not fetched data')
    print(f'  tetrahedral 4 reads vs trilinear 8 on the film LUT: max |tet-tri| '
          f'{np.abs(tet - tri).max():.3e} (the LUT is additively separable, so this '
          f'cannot discriminate); max err vs truth {np.abs(tet - exact).max():.3e} vs '
          f'{np.abs(tri - exact).max():.3e}')
    u = np.arange(SIZE) / (SIZE - 1)
    bb, gg, rr = np.meshgrid(u, u, u, indexing='ij')
    tab = np.ones((SIZE, SIZE, SIZE, 4))
    tab[..., 0] = rr * gg * bb
    ex = pts[..., 0] * pts[..., 1] * pts[..., 2]
    print(f'  non-separable xyz: trilinear max '
          f'{np.abs(trilinear(tab, pts)[..., 0] - ex).max():.3e}, tetrahedral max '
          f'{np.abs(tetrahedral(tab, pts)[..., 0] - ex).max():.3e}')


def p4_capacity():
    """Exact 16F/32F capacity limits for groupshared and constant buffers."""
    print('P4 storage limits (exact):')
    for name, cap in (('groupshared', 32 * 1024), ('cbuffer', 64 * 1024)):
        for fmt, bpt in (('RGBA16F', 8), ('RGBA32F', 16)):
            n = 1
            while (n + 1) ** 3 * bpt <= cap:
                n += 1
            print(f'  {name:11s} {fmt}: max n={n:2d} ({n ** 3 * bpt} B of {cap} B)')
    print(f'  1D curve 1024 x RGBA32F in cbuffer: {1024 * 16} B of {64 * 1024} B')


def op_family():
    """Pointwise colour ops as 33^3 LUTs: multilinear mode rank.

    A 3D LUT is the right memory class only when an op genuinely mixes the
    three axes. Affine, matrix, per-channel curve, and additively separable
    ops have mode rank 1-2; a low rank means the op is cheaper as ALU than as
    a LUT fetch, while a full-rank op needs the LUT.
    """
    u = np.arange(SIZE) / (SIZE - 1)
    bb, gg, rr = np.meshgrid(u, u, u, indexing='ij')
    c = np.stack([rr, gg, bb], -1)
    lum = np.array([0.2126, 0.7152, 0.0722])
    hue = np.array([[0.90, 0.10, 0.00], [0.05, 0.90, 0.05], [0.00, 0.10, 0.90]])
    sat = lum[None, :] + 0.6 * (np.eye(3) - lum[None, :])
    fields = {
        'identity': c,
        'hue matrix': c @ hue.T,
        'saturation': c @ sat.T,
        'grade affine': c * np.array([1.02, 0.98, 0.95]) + np.array([0.01, 0, 0]),
        'gamma 2.2': c ** 2.2,
        'film LUT': lut_continuous(rr, gg, bb),
        'product xyz': (rr * gg * bb)[..., None] * np.ones(3),
    }
    print('pointwise colour ops as 33^3 LUTs (max mode rank at 1e-12 energy):')
    for name, v in fields.items():
        ranks = []
        for ch in range(3):
            for mode in range(3):
                m = np.moveaxis(v[..., ch], mode, 0).reshape(SIZE, -1)
                sv = np.linalg.svd(m, compute_uv=False)
                e = np.cumsum(sv ** 2) / np.sum(sv ** 2)
                ranks.append(int(np.searchsorted(e, 1 - 1e-12) + 1))
        print(f'  {name:14s} {max(ranks)}')


def separable_blur():
    """Separable vs direct 2D convolution: numerically identical, fewer taps."""
    n = 96
    y, x = np.mgrid[0:n, 0:n]
    img = np.sin(x * 0.21) * np.cos(y * 0.17) + 0.5 * np.sin((x + y) * 0.08) + 0.1 * x / n

    def conv(img, k, axes):
        r = k.size // 2
        p = np.pad(img, [(r, r) if a in axes else (0, 0) for a in range(2)], mode='edge')
        out = np.zeros_like(img)
        for j in range(k.size):
            if axes == (0,):
                out += k[j] * p[j:j + n, :]
            elif axes == (1,):
                out += k[j] * p[:, j:j + n]
            else:
                for l in range(k.size):
                    out += k[j] * k[l] * p[j:j + n, l:l + n]
        return out

    print('separable neighbourhood ops (2D Gaussian):')
    for r in (1, 2, 4, 8):
        xs = np.arange(-r, r + 1)
        k = np.exp(-xs ** 2 / (2 * (r / 2 if r > 1 else 0.6) ** 2))
        k /= k.sum()
        direct = conv(img, k, (0, 1))
        sep = conv(conv(img, k, (0,)), k, (1,))
        print(f'  r={r}: taps direct {(2 * r + 1) ** 2:3d} separable {2 * (2 * r + 1):3d}; '
              f'max|direct-sep| {np.abs(direct - sep).max():.2e}')


def precision_chain():
    """Three pointwise stages under fp32/fp16/fixed-point intermediates."""
    pts = _sample_points()

    def stage(p, dt):
        a = p.astype(dt)
        a = a * np.array([1.02, 0.98, 0.95], dtype=dt) + np.array([0.01, 0.0, 0.002], dtype=dt)
        m = np.array([[0.90, 0.10, 0.00], [0.05, 0.90, 0.05], [0.00, 0.10, 0.90]], dtype=dt)
        a = a @ m.T
        lum = np.array([0.2126, 0.7152, 0.0722], dtype=dt)
        y = (a * lum).sum(-1, keepdims=True)
        return y + np.array(0.6, dtype=dt) * (a - y)

    ref = pts
    for _ in range(3):
        ref = stage(ref, np.float64)
    print('three pointwise stages (grade, hue, saturation):')
    for name, dt in (('fp32', np.float32), ('fp16', np.float16)):
        a = pts
        for _ in range(3):
            a = stage(a, dt)
        e = np.abs(a.astype(np.float64) - ref)
        print(f'  {name}: max {e.max():.2e} rms {np.sqrt((e * e).mean()):.2e}')
    for bits in (8, 10, 12, 16):
        q = 2 ** bits - 1
        a = pts
        for _ in range(3):
            a = np.round(np.clip(stage(a, np.float64), 0, 1) * q) / q
        e = np.abs(a - ref)
        print(f'  {bits:2d}-bit intermediate: max {e.max():.2e} rms {np.sqrt((e * e).mean()):.2e}')


def filter_families():
    """Non-linear neighbourhoods, frequency domain, and the alpha contract."""
    pts = _sample_points()
    u = np.arange(SIZE) / (SIZE - 1)
    bb, gg, rr = np.meshgrid(u, u, u, indexing='ij')
    med = np.median(np.stack([rr, gg, bb], -1), axis=-1)
    exact = np.median(pts, axis=-1)
    for k in (SIZE, 65):
        if k != SIZE:
            uu = np.arange(k) / (k - 1)
            bb, gg, rr = np.meshgrid(uu, uu, uu, indexing='ij')
            med = np.median(np.stack([rr, gg, bb], -1), axis=-1)
        tab = np.stack([med, med, med, np.ones_like(med)], -1)
        e = np.abs(trilinear(tab, pts)[..., 0] - exact)
        print(f'median as {k}^3 LUT: max {e.max():.2e} rms {np.sqrt((e * e).mean()):.2e}')

    n = 96
    y, x = np.mgrid[0:n, 0:n]
    img = np.sin(x * 0.21) * np.cos(y * 0.17) + 0.5 * np.sin((x + y) * 0.08) + 0.1 * x / n

    def maxfilt(a, r, axes):
        p = np.pad(a, [(r, r) if ax in axes else (0, 0) for ax in range(2)], mode='edge')
        out = np.full_like(a, -np.inf)
        for dy in range(2 * r + 1):
            for dx in range(2 * r + 1):
                if axes == (0, 1):
                    out = np.maximum(out, p[dy:dy + n, dx:dx + n])
                elif axes == (0,):
                    out = np.maximum(out, p[dy:dy + n, :])
                else:
                    out = np.maximum(out, p[:, dx:dx + n])
        return out
    for r in (2, 4):
        direct = maxfilt(img, r, (0, 1))
        sep = maxfilt(maxfilt(img, r, (0,)), r, (1,))
        print(f'box max r={r}: taps direct {(2 * r + 1) ** 2} separable {2 * (2 * r + 1)}; '
              f'max|direct-sep| {np.abs(direct - sep).max():.2e}')

    r = 8
    xs = np.arange(-r, r + 1)
    k = np.exp(-xs ** 2 / (2 * (r / 2) ** 2))
    k /= k.sum()
    K2 = np.outer(k, k)
    p = np.pad(img, r, mode='constant')
    m = n + 2 * r
    sp = np.zeros((m, m))
    for dy in range(2 * r + 1):
        for dx in range(2 * r + 1):
            sp[dy:, dx:] += K2[dy, dx] * p[:m - dy, :m - dx]
    sp = sp[r:r + n, r:r + n]
    Kf = np.zeros((m, m))
    Kf[:2 * r + 1, :2 * r + 1] = K2
    ff = np.fft.irfft2(np.fft.rfft2(p) * np.fft.rfft2(Kf), s=p.shape)[r:r + n, r:r + n]
    print(f'frequency-domain blur vs spatial: max {np.abs(ff - sp).max():.2e}; '
          f'FFT needs forward + multiply + inverse passes over the full image')

    a = np.array([1.0, 0, 0, 0])
    b = np.array([0, 1.0, 0, 1.0])
    bg = np.array([0, 0, 1.0])
    st = 0.5 * a + 0.5 * b
    pm = 0.5 * a[:3] * a[3] + 0.5 * b[:3] * b[3]
    pa = 0.5 * a[3] + 0.5 * b[3]
    o_st = st[:3] * st[3] + bg * (1 - st[3])
    o_pm = pm + bg * (1 - pa)
    print(f'filtering RGBA before compositing: straight {o_st} vs premultiplied {o_pm}; '
          f'max diff {np.abs(o_st - o_pm).max():.2f}')


def resampling_ops():
    """Geometric resampling: one gather, but the filter choice changes error.

    A warp costs one dependent read per output pixel whatever the filter, so
    its memory class is the same as a LUT fetch. Nearest/bilinear/bicubic and
    prefiltered downscaling are compared against the analytic function.
    """
    n = 256
    y, x = np.mgrid[0:n, 0:n]
    X = (x + 0.5) / n
    Y = (y + 0.5) / n

    def f(a, b):
        return np.sin(2 * np.pi * a) * np.cos(3 * np.pi * b) + 0.3 * np.sin(6 * np.pi * (a + b))

    img = f(X, Y)

    def sample(img, xc, yc, mode):
        n = img.shape[0]
        u = xc * n - 0.5
        v = yc * n - 0.5

        def at(i, j):
            return img[np.clip(j, 0, n - 1), np.clip(i, 0, n - 1)]
        i0 = np.floor(u).astype(int)
        j0 = np.floor(v).astype(int)
        fu, fv = u - i0, v - j0
        if mode == 'nearest':
            return at(np.floor(u + 0.5).astype(int), np.floor(v + 0.5).astype(int))
        if mode == 'bilinear':
            return (at(i0, j0) * (1 - fu) * (1 - fv) + at(i0 + 1, j0) * fu * (1 - fv) +
                    at(i0, j0 + 1) * (1 - fu) * fv + at(i0 + 1, j0 + 1) * fu * fv)

        def w(t):
            t = np.abs(t)
            return np.where(t <= 1, 1.5 * t ** 3 - 2.5 * t ** 2 + 1,
                            np.where(t < 2, -0.5 * t ** 3 + 2.5 * t ** 2 - 4 * t + 2, 0))
        out = np.zeros_like(u)
        for dj in range(-1, 3):
            for di in range(-1, 3):
                out += w(u - (i0 + di)) * w(v - (j0 + dj)) * at(i0 + di, j0 + dj)
        return out

    th = np.deg2rad(20.0)
    s = 1.3
    cx = (x + 0.5) / n - 0.5
    cy = (y + 0.5) / n - 0.5
    sx = (np.cos(th) * cx + np.sin(th) * cy) / s + 0.5
    sy = (-np.sin(th) * cx + np.cos(th) * cy) / s + 0.5
    exact = f(sx, sy)
    inside = (sx >= 0) & (sx <= 1) & (sy >= 0) & (sy <= 1)
    print('geometric warp (rotate 20 deg, scale 1.3), error vs exact:')
    for mode in ('nearest', 'bilinear', 'bicubic'):
        e = np.abs(sample(img, sx, sy, mode) - exact)[inside]
        print(f'  {mode:8s} max {e.max():.2e} rms {np.sqrt((e * e).mean()):.2e}')

    # 4x downscale: compare with the exact target-pixel integral (16x supersample).
    m = n // 4
    sub = (np.arange(16) + 0.5) / 16 * 4
    ideal = np.zeros((m, m))
    for a in sub:
        for b in sub:
            gx = (np.arange(m)[None, :] * 4 + b) / n
            gy = (np.arange(m)[:, None] * 4 + a) / n
            ideal += f(gx, gy)
    ideal /= 16 * 16
    U = (np.arange(m) + 0.5) * 4 - 0.5  # block centre in source index units
    xs = np.arange(-8, 9)
    gauss = np.exp(-xs ** 2 / (2 * 2.0 ** 2))
    gauss /= gauss.sum()
    for name in ('point', 'bilinear', 'box 4x4', 'gauss s=2'):
        out = np.zeros((m, m))
        for j in range(m):
            for i in range(m):
                uu, vv = U[i], U[j]
                if name == 'point':
                    out[j, i] = img[int(np.floor(vv + 0.5)), int(np.floor(uu + 0.5))]
                elif name == 'bilinear':
                    i0, j0 = int(np.floor(uu)), int(np.floor(vv))
                    fu, fv = uu - i0, vv - j0
                    out[j, i] = (img[j0, i0] * (1 - fu) * (1 - fv) + img[j0, i0 + 1] * fu * (1 - fv) +
                                 img[j0 + 1, i0] * (1 - fu) * fv + img[j0 + 1, i0 + 1] * fu * fv)
                elif name == 'box 4x4':
                    out[j, i] = img[j * 4:j * 4 + 4, i * 4:i * 4 + 4].mean()
                else:
                    acc = 0.0
                    for dj, wv in zip(range(-8, 9), gauss):
                        for di, wu in zip(range(-8, 9), gauss):
                            acc += wv * wu * img[np.clip(j * 4 + 2 + dj, 0, n - 1),
                                                np.clip(i * 4 + 2 + di, 0, n - 1)]
                    out[j, i] = acc
        e = np.abs(out - ideal)
        print(f'  downscale 4x {name:9s}: max {e.max():.2e} rms {np.sqrt((e * e).mean()):.2e}')


def color_spaces():
    """Where a colour op runs changes the result: sRGB vs linear vs OKLab.

    Blending and saturation are compared in encoded sRGB and in linear light,
    8/10/12-bit quantisation is measured as OKLab distance, and hue rotation
    in RGB is compared with hue rotation in OKLab.
    """
    pts = _sample_points()

    def s2l(v):
        return _srgb_to_linear(v)

    def l2s(v):
        return _linear_to_srgb(v)

    def oklab(c):
        return _oklab(c)

    def oklab_inv(lab):
        return _oklab_inv(lab)

    lum = np.array([0.2126, 0.7152, 0.0722])
    naive = s2l(0.5 * (l2s(pts) + l2s(pts[::-1])))
    correct = 0.5 * (pts + pts[::-1])
    e = np.abs(naive - correct)
    print(f'blend in sRGB vs linear: max {e.max():.2e} rms {np.sqrt((e * e).mean()):.2e}')

    def sat(v, s):
        return lum + s * (v - lum)
    e = np.abs(sat(pts, 0.5) - s2l(sat(l2s(pts), 0.5)))
    print(f'saturation in sRGB vs linear: max {e.max():.2e} rms {np.sqrt((e * e).mean()):.2e}')

    for bits, space in ((8, 'sRGB'), (8, 'linear'), (10, 'linear'), (12, 'linear')):
        q = 2 ** bits - 1
        enc = l2s(pts) if space == 'sRGB' else pts
        dec = s2l(np.round(enc * q) / q) if space == 'sRGB' else np.round(enc * q) / q
        de = np.linalg.norm(oklab(dec) - oklab(pts), axis=-1)
        print(f'{bits:2d}-bit {space:6s}: OKLab dE max {de.max():.2e} rms {np.sqrt((de * de).mean()):.2e}')

    th = np.deg2rad(20.0)
    m = np.array([[0.90, 0.10, 0.00], [0.05, 0.90, 0.05], [0.00, 0.10, 0.90]])
    rgb_h = pts @ m.T
    lab = oklab(pts)
    ca, sa = np.cos(th), np.sin(th)
    lab2 = lab.copy()
    lab2[..., 1] = lab[..., 1] * ca - lab[..., 2] * sa
    lab2[..., 2] = lab[..., 1] * sa + lab[..., 2] * ca
    ok_h = oklab_inv(lab2)
    de = np.linalg.norm(oklab(rgb_h) - oklab(ok_h), axis=-1)
    print(f'hue rotation RGB vs OKLab: dE max {de.max():.2e} rms {np.sqrt((de * de).mean()):.2e}; '
          f'OKLab result range {ok_h.min():.2f}..{ok_h.max():.2f} (needs gamut mapping)')


def storage_formats():
    """Texture formats: precision formats vs 4x4 block compression.

    A 4096-step linear ramp shows the number of distinct levels each format
    keeps. A smooth colour image compares 8-bit, 16F and a BC1-like 4x4 block
    code (min/max endpoints, four palette levels, 2-bit indices = 4 bpp).
    """
    ramp = np.linspace(0, 1, 4096)
    formats = (
        ('8-bit sRGB', _srgb_to_linear(np.round(_linear_to_srgb(ramp) * 255) / 255)),
        ('8-bit linear', np.round(ramp * 255) / 255),
        ('10-bit linear', np.round(ramp * 1023) / 1023),
        ('12-bit linear', np.round(ramp * 4095) / 4095),
        ('16F', np.float16(ramp).astype(np.float64)),
    )
    print('4096-step linear ramp (OKLab step, max is at the dark end):')
    for name, dec in formats:
        lab = _oklab(np.stack([dec, dec, dec], -1))
        step = np.linalg.norm(np.diff(lab, axis=0), axis=-1)
        step = step[step > 1e-12]
        print(f'  {name:13s} levels {len(np.unique(dec)):5d} OKLab step max {step.max():.2e} '
              f'median {np.median(step):.2e}')

    n = 64
    y, x = np.mgrid[0:n, 0:n]
    X, Y = (x + 0.5) / n, (y + 0.5) / n
    img = np.clip(np.stack([0.5 + 0.5 * np.sin(6 * X + 2 * Y),
                           0.5 + 0.5 * np.cos(12 * X * Y),
                           0.5 + 0.5 * np.sin(10 * X * Y)], -1), 0, 1)

    def block4(img):
        out = np.zeros_like(img)
        for by in range(0, img.shape[0], 4):
            for bx in range(0, img.shape[1], 4):
                blk = img[by:by + 4, bx:bx + 4]
                lo = blk.reshape(-1, 3).min(0)
                hi = blk.reshape(-1, 3).max(0)
                pal = np.array([lo, lo + (hi - lo) / 3, lo + 2 * (hi - lo) / 3, hi])
                idx = ((blk[..., None, :] - pal[None, None, :, :]) ** 2).sum(-1).argmin(-1)
                out[by:by + 4, bx:bx + 4] = pal[idx]
        return out

    print('smooth 64x64 colour image:')
    for name, dec in (('8-bit', np.round(img * 255) / 255),
                      ('16F', np.float16(img).astype(np.float64)),
                      ('4x4 block 4bpp', block4(img))):
        e = np.abs(dec - img)
        mse = (e ** 2).mean()
        print(f'  {name:15s} max {e.max():.2e} rms {np.sqrt(mse):.2e} '
              f'PSNR {10 * np.log10(1 / mse):.1f} dB')


def temporal_ops():
    """Temporal kernels for sequences and accumulation precision.

    Motion blur / temporal denoise are 1D convolutions along time: the box
    kernel has large frequency sidelobes, a tent or Gaussian decays faster.
    Averaging many frames is then checked in fp16 and fp32 against fp64.
    """
    n = 9
    xs = np.arange(n) - (n - 1) / 2
    kernels = {'box': np.ones(n), 'tent': (n + 1) / 2 - np.abs(xs),
               'gauss s=2': np.exp(-xs ** 2 / (2 * 2.0 ** 2))}
    w = np.linspace(0, np.pi, 8192)
    print('temporal kernels of length 9 (normalised frequency response):')
    for name, k in kernels.items():
        k = k / k.sum()
        H = np.abs(np.exp(-1j * np.outer(w, np.arange(n))) @ k)
        z = np.where(H < 1e-3)[0]
        fz = w[z[0]] / np.pi if z.size else np.nan
        side = H[z[0]:].max() if z.size else H.max()
        half = w[np.where(H < 0.5)[0][0]] / np.pi
        print(f'  {name:9s} H(pi) {H[-1]:.4f} half-cutoff {half:.3f}pi '
              f'first zero {fz:.3f}pi max sidelobe {side:.4f}')

    m = 64
    y, x = np.mgrid[0:m, 0:m]

    def frame(k, total):
        return (0.5 + 0.4 * np.sin(2 * np.pi * (x / m + k / total)) *
                np.cos(2 * np.pi * (y / m - k / (total + 7))) + 0.01 * np.sin(k * 0.7))

    def mean_seq(frames, dt):
        acc = np.zeros_like(frames[0], dtype=dt)
        for k, fr in enumerate(frames, 1):
            acc = (acc * (k - 1) + fr.astype(dt)) / np.array(k, dtype=dt)
        return acc.astype(np.float64)

    print('sequential frame average vs fp64:')
    for total in (16, 64, 256):
        frames = [frame(k, total) for k in range(total)]
        ref = np.mean(np.stack(frames), axis=0)
        for name, dt in (('fp16', np.float16), ('fp32', np.float32)):
            e = np.abs(mean_seq(frames, dt) - ref)
            print(f'  N={total:3d} {name}: max {e.max():.2e} rms {np.sqrt((e * e).mean()):.2e}')


def global_ops():
    """Global statistics are not per-pixel stages.

    Histogram equalisation and auto-levels reduce over the whole image, so
    their curve depends on content and cannot be fused into the fifth-stage
    tail. Two deterministic images show the curve spread and the error of
    applying the other image's curve.
    """
    n = 128
    y, x = np.mgrid[0:n, 0:n]
    X, Y = (x + 0.5) / n, (y + 0.5) / n
    a = np.stack([0.5 + 0.5 * np.sin(4 * X) * np.cos(3 * Y), X, 0.5 + 0.5 * X * Y], -1)
    b = np.stack([np.where(X < 0.5, 0.05, 0.95), np.where(Y < 0.3, 0.1, 0.8), X * Y], -1)

    def curve(img, ch, bins=256):
        h, _ = np.histogram(img[..., ch], bins=bins, range=(0, 1))
        return (np.arange(bins) + 0.5) / bins, np.cumsum(h) / h.sum()

    print('global statistics (histogram equalisation):')
    for ch in range(3):
        ca, ha = curve(a, ch)
        cb, hb = curve(b, ch)
        e = np.abs(np.interp(a[..., ch], ca, ha) - np.interp(a[..., ch], cb, hb))
        print(f'  ch{ch}: max curve diff {np.abs(ha - hb).max():.3f}; other curve on A '
              f'max {e.max():.3f} rms {np.sqrt((e * e).mean()):.3f}; auto-level range '
              f'A {a[..., ch].min():.2f}..{a[..., ch].max():.2f} '
              f'B {b[..., ch].min():.2f}..{b[..., ch].max():.2f}')


if __name__ == '__main__':
    mixed_term()
    capacity()
    cost_model()
    p5b_design()
    p2_two_level()
    p3_gather()
    p4_capacity()
    op_family()
    separable_blur()
    precision_chain()
    filter_families()
    resampling_ops()
    color_spaces()
    storage_formats()
    temporal_ops()
    global_ops()
    if '--dump' in sys.argv:
        hardware_models()
        p5_search()
        axis_decomposition()
        value_precision()
        grid_family()
        p5c_direction()
        error_budget()
        p5e_boundary()
        p8_family()
        p5b_predict()
        p5b_eval()
        p5b_weights()
        signed_lerp_scan()
        p5b_full()
