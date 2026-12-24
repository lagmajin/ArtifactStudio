"""Phase395: CPU references and GPU comparison on the valid premul materials.

Canonical mode304 (meter.cu / measure.py / tilesum.hlsl+reduce.hlsl / phase369
reference.py), over pixels with alpha > 0:
    y_single = SUM(premul_luma) / SUM(alpha)
The extra-alpha formula from phase389 evaluate.py is computed only as the
hypothetical wrong oracle:
    y_double = SUM(premul_luma * alpha) / SUM(alpha)
On correctly premultiplied input premul_luma = alpha * straight_luma, so the
canonical form is the alpha-weighted straight mean with alpha applied once; the
double form applies alpha a second time. Mode 301 is the mean of unpremultiplied
luma over opaque pixels (alpha > 0.99).
"""
import json
from pathlib import Path

import numpy as np

LUMA = np.array([0.2126, 0.7152, 0.0722])
OUT = Path(__file__).resolve().parents[3] / 'output/ImageAlgebraLab/phase393_396'
W, H = 3840, 2160
FLOOR, CEIL, KEY = 0.25, 4.0, 0.18


def clampk(y):
    return float(min(CEIL, max(FLOOR, KEY / max(0.001, y))))


def cpu_refs(src, mode):
    luma = src[..., :3] @ LUMA
    a = src[..., 3]
    if mode == 304:
        m = a > 0
        sa = float(a[m].sum())
        y_single = float(luma[m].sum() / sa)
        y_double = float((luma[m] * a[m]).sum() / sa)
        return {'y_single': y_single, 'y_double': y_double,
                'k_single': clampk(y_single), 'k_double': clampk(y_double)}
    m = a > 0.99
    y = float((luma[m] / a[m]).mean())
    return {'y_301': y, 'k_301': clampk(y), 'n_opaque': int(m.sum())}


def graded_check(key, src, gpu_gain):
    p = OUT / f'graded-{key}.bin'
    if not p.exists():
        return {'graded_present': False}
    g32 = np.fromfile(p, dtype=np.float32).reshape(H, W, 4)
    g = g32.astype(np.float64)
    expect = src.copy()
    expect[..., :3] = src[..., :3] * np.asarray(gpu_gain[:3], dtype=np.float64)
    g_alpha = np.ascontiguousarray(g32[..., 3]).view(np.uint32)
    src_alpha = np.ascontiguousarray(src[..., 3].astype(np.float32)).view(np.uint32)
    return {
        'graded_present': True,
        'graded_max_rgb_diff': float(np.abs(g[..., :3] - expect[..., :3]).max()),
        'graded_alpha_bit_diff': int((g_alpha != src_alpha).sum()),
        'graded_finite': bool(np.isfinite(g).all()),
    }


def main():
    results = json.loads((OUT / 'results.json').read_text(encoding='utf-8'))
    report = {}
    all_pass = True

    for key, entry in results.items():
        name, mode_s = key.rsplit('-', 1)
        mode = int(mode_s)
        src = np.fromfile(OUT / f'{name}.rgba32f', dtype=np.float32).reshape(H, W, 4).astype(np.float64)
        gpu = np.asarray(entry['gain'][:3], dtype=np.float64)
        r = cpu_refs(src, mode)
        r['gpu_gain'] = [float(v) for v in gpu]

        if mode == 304:
            d_single = float(np.abs(gpu - r['k_single']).max())
            gap_double = float(np.abs(gpu - r['k_double']).max())
            formulas_differ = abs(r['k_single'] - r['k_double']) > 0.05
            match_single = d_single < 1e-4
            # The far-from-double requirement applies only where the two hypotheses
            # actually predict different gains (the ramp); on 0/1 alpha they coincide.
            ok = match_single and (not formulas_differ or gap_double > 0.05)
            r.update(gpu_vs_single_max_diff=d_single, gpu_vs_double_gap=gap_double,
                     formulas_differ=bool(formulas_differ),
                     pass_single_not_double=bool(ok))
            msg = (f"{key:18} gpu {gpu[0]:.6f} single {r['k_single']:.6f} "
                   f"double {r['k_double']:.6f} dSingle {d_single:.1e} "
                   f"gapDouble {gap_double:.3f} {'PASS' if ok else 'FAIL'}")
        else:
            d = float(np.abs(gpu - r['k_301']).max())
            ok = d < 1e-4
            r.update(gpu_vs_301_max_diff=d, pass_301=bool(ok))
            msg = (f"{key:18} gpu {gpu[0]:.6f} k301 {r['k_301']:.6f} "
                   f"diff {d:.1e} {'PASS' if ok else 'FAIL'}")

        gc = graded_check(key, src, gpu)
        r.update(gc)
        if gc.get('graded_present'):
            gok = (gc['graded_max_rgb_diff'] < 1e-4 and
                   gc['graded_alpha_bit_diff'] == 0 and gc['graded_finite'])
            r['graded_pass'] = bool(gok)
            ok = ok and gok
            msg += (f" | graded rgbDiff {gc['graded_max_rgb_diff']:.1e} "
                    f"aBitDiff {gc['graded_alpha_bit_diff']} {'OK' if gok else 'BAD'}")

        r['pass'] = bool(ok)
        all_pass = all_pass and ok
        report[key] = r
        print(msg, flush=True)

    for name in ('grayRamp', 'grayHole'):
        g301 = report.get(f'{name}-301', {}).get('gpu_gain', [None])[0]
        g304 = report.get(f'{name}-304', {}).get('gpu_gain', [None])[0]
        if g301 is not None and g304 is not None:
            agree = abs(g301 - g304) < 1e-4
            report[f'{name}-301-vs-304'] = {'gain_301': g301, 'gain_304': g304, 'agree': bool(agree)}
            all_pass = all_pass and agree
            print(f'{name:18} 301 {g301:.6f} vs 304 {g304:.6f} agree={agree}', flush=True)

    report['all_pass'] = bool(all_pass)
    (OUT / 'report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8', newline='\n')
    print('ALL PASS' if all_pass else 'SOME CHECKS FAILED', flush=True)
    raise SystemExit(0 if all_pass else 1)


if __name__ == '__main__':
    main()
