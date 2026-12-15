"""CPU curve experiment. See CpuPlan.md for the selection criteria."""
import hashlib
import json
import tempfile
from pathlib import Path

import numpy as np

path = Path(__file__).resolve()
root = path.parents[3] / 'output/ImageAlgebraLab/phase188'
root.mkdir(parents=True, exist_ok=True)
out = Path(tempfile.mkdtemp(prefix='curve-', dir=root))
y, x = np.indices((256, 512))
u = (x + y % 64 / 64) / 512
v = np.select([y < 64, y < 128, y < 192],
              [3*u-.25, .03*u*u, np.where(x%17 == 0, 4., (x//32)%2*.7)], .8)
alpha = np.where(y < 192, 1., u).astype('f4')
src = np.stack([v, v*.75, v*.5], axis=2).astype('f4') * alpha[..., None]
power = np.array([.85, 1., 1.15])
rgb = src.clip(0, 1)
ref = rgb.astype('f8') ** power
regions = dict(full=slice(None), hdr=slice(64), dark=slice(64,128),
               lines=slice(128,192), alpha=slice(192,None))
results = []
for n in [64, 128, 256, 512, 1024]:
    exact = np.linspace(0, 1, n)[:, None] ** power
    pos = rgb * np.float32(n-1)
    i = pos.astype('i4')
    f = pos - i.astype('f4')
    for fmt, dtype in [('UNORM8','u1'), ('UNORM16','u2'), ('float16','f2'), ('float32','f4')]:
        if dtype.startswith('u'):
            scale = np.iinfo(dtype).max
            table = np.rint(exact*scale).astype(dtype).astype('f4') / np.float32(scale)
        else:
            table = exact.astype(dtype).astype('f4')
        lo = table[i, np.arange(3)]
        hi = table[np.minimum(i+1,n-1), np.arange(3)]
        image = np.dstack((lo + f*(hi-lo), alpha))
        error = np.abs(image[..., :3] - ref)
        metrics = {}
        for name, rows in regions.items():
            d = error[rows]
            pixels = image[rows,...,:3]
            metrics[name] = dict(maximum=float(d.max()), rms=float(np.sqrt(np.mean(d*d))),
                                 p99=float(np.percentile(d,99)), over=int((d>1/1024).sum()),
                                 minimum_rgb=float(pixels.min()), maximum_rgb=float(pixels.max()))
        results.append(dict(entries=n, format=fmt, bytes=n*3*np.dtype(dtype).itemsize,
                            finite=bool(np.isfinite(image).all()),
                            alpha_equal=image[...,3].tobytes()==alpha.tobytes(), metrics=metrics))
base = next(r for r in results if r['entries']==256 and r['format']=='float32')
for r in results:
    m = r['metrics']['full']
    r['candidate'] = bool(r['finite'] and r['alpha_equal'] and not m['over']
                          and m['rms'] <= base['metrics']['full']['rms'])
best = min((r for r in results if r['candidate']),
           key=lambda r:(r['bytes'], r['metrics']['full']['rms']), default=None)
record = dict(numpy=np.__version__, script=hashlib.sha256(path.read_bytes()).hexdigest(),
              input_hash=hashlib.sha256(src.tobytes()+alpha.tobytes()).hexdigest(), results=results)
(out/'metrics.json').write_text(json.dumps(record, indent=2, allow_nan=False)+'\n', encoding='utf-8')
print(out)
print(record['script'], record['input_hash'])
for r in results:
    m = r['metrics']['full']
    print(r['entries'], r['format'], r['bytes'], '%.6g %.6g' % (m['maximum'],m['rms']),
          m['over'], r['candidate'], '*' if r is best else '')
print('finite and alpha preserved:', all(r['finite'] and r['alpha_equal'] for r in results))
