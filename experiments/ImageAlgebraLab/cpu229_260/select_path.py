"""Independent 1080p cases. Pass a calibration sweep.json to override the recorded fit."""
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
from run import root, twice, bounds, update, benchmark, measure

out = Path(tempfile.mkdtemp(dir=root))
print(out)
if len(sys.argv)>1:
    data = json.loads(Path(sys.argv[1]).read_text())
    full = np.median([v['timing'][0]['median_ms'] for v in data.values()])
    small,large,one,many = [data[k]['timing'][1]['median_ms']
                            for k in ('center2','center70','strokes1','strokes64')]
else:
    full,small,large,one,many = [17.9086, 2.3425, 12.1478, 2.367, 3.6841]
unit = (large-small)/(1344*756-38*21)
box = (many-one)/63
fixed = small-box-unit*38*21


def estimate(boxes):
    return fixed+box*len(boxes)+unit*sum(h*w for _,_,h,w in boxes)


y,x = np.ogrid[:1080,:1920]
src = np.cos(x*.17-y*.07)+3*(x%23==0)
old = twice(src)
cases = {}
for p in (80,88,92):
    h,w = 1080*p//100,1920*p//100
    cases[f'261-{p}'] = [((1080-h)//2,(1920-w)//2,h,w)]
for n in (8,32,128):
    cases[f'262-{n}'] = [(300+i//8*15,800+i%8*20,13,17) for i in range(n)]
for n in (8,48,128):
    cases[f'263-{n}'] = [(i*173%1067,i*557%1903,13,17) for i in range(n)]
for n in (16,64,192):
    cases[f'264-{n}'] = [(500,900,13,17)]*n
results = {}
for name,boxes in cases.items():
    z = src.copy()
    for i,j,h,w in boxes:
        z[i:i+h,j:j+w] += .125
    costs = [float(full),estimate(boxes),estimate(bounds(boxes))]
    choice = int(np.argmin(costs))
    paths = (lambda:twice(z),lambda:update(old,z,boxes),lambda:update(old,z,bounds(boxes)))
    ref,ms = measure(paths[0])
    first = [ms]
    errors = []
    for fn in paths[1:]:
        img,ms = measure(fn)
        first.append(ms)
        errors.append(float(np.max(abs(img-ref))))
    stats = benchmark(paths,first)
    med = [v['median_ms'] for v in stats]
    ratio = med[choice]/min(med)
    passed = max(errors)<=1e-10 and ratio<=1.10
    results[name] = dict(predictions=costs,choice=choice,ratio=ratio,passed=passed,
                         errors=errors,timing=stats)
    print(name,choice,*(round(v,3) for v in med),round(ratio,3),passed,flush=True)
(out/'selection.json').write_text(json.dumps(results,indent=2,allow_nan=False),encoding='utf-8')
