"""Audit phase188 postprocessing in bounded row strips."""
import numpy as np


def audit(folder, w, h, compact=False):
    def surface(name):
        path = folder / (name + '.bin')
        if path.stat().st_size != w * h * 16:
            raise ValueError(f'Incorrect size: {path}')
        return np.memmap(path, dtype='<f4', mode='r', shape=(h, w, 4))

    base = surface('A')
    last = 511 if compact else 255
    power = np.array([.85, 1., 1.15])
    table = (np.arange(last+1)[:, None] / last) ** power
    if compact:
        table = np.floor(table*65535+.5)/65535
    table = table.astype('f4').astype('f8')
    peak = squares = 0.
    report = {}
    for effect, limit in [('curve', 2e-6), ('alu', 2e-5)]:
        fused, stage = [surface(effect + suffix) for suffix in ('_fused', '_stage')]
        stats = {}
        mismatches = 0
        for y in range(0, h, 64):
            a, b, c = (img[y:y+64] for img in (base, fused, stage))
            if not all(np.isfinite(img).all() for img in (a, b, c)):
                raise ValueError(f'Nonfinite data near row {y}')
            mismatches += int(np.count_nonzero(b.view('u4') != c.view('u4')))
            rgb = a[..., :3].astype('f8')
            if effect == 'curve':
                t = rgb.clip(0, 1) * last
                analytic = np.abs(b[..., :3] - rgb.clip(0, 1)**power)
                peak = max(peak, float(analytic.max()))
                squares += float(np.sum(analytic**2))
                i = t.astype('i4')
                lo = table[i, np.arange(3)]
                ref = lo + (t-i) * (table[np.minimum(i+1, last), np.arange(3)] - lo)
            else:
                ref = rgb * [1.02, 1., .98] + [.01, -.005, .02]
            rows, cols = np.ogrid[y:y+len(a), :w]
            masks = dict(full=slice(None), edge=(rows<4)|(rows>=h-4)|(cols<4)|(cols>=w-4),
                         negative=(rgb<0).any(2), hdr=(rgb>1).any(2),
                         partial=(a[..., 3]>0)&(a[..., 3]<1))
            for label, img in [('fused', b), ('stage', c)]:
                err = np.abs(img[..., :3] - ref)
                alpha = img[..., 3].view('u4') != a[..., 3].view('u4')
                for region, mask in masks.items():
                    s = stats.setdefault(label+'_'+region, dict(n=0, maximum=0., squares=0., alpha=0))
                    d = err[mask]
                    s['n'] += d.size
                    s['maximum'] = max(s['maximum'], float(d.max(initial=0)))
                    s['squares'] += float(np.sum(d*d))
                    s['alpha'] += int(alpha[mask].sum())
        for s in stats.values():
            total = s.pop('squares')
            s['rms'] = (total/s['n'])**.5 if s['n'] else None
        report[effect] = dict(regions=stats, different_components=mismatches,
                              passed=mismatches == 0 and all(
                                  s['maximum'] <= limit and not s['alpha'] for s in stats.values()))
    report['curve']['analytic'] = dict(maximum=peak, rms=(squares/(3*w*h))**.5)
    return report
