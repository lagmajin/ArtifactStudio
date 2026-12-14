"""Run in output/ImageAlgebraLab/phase99_104 after measure.ps1."""
import hashlib
import json
import math
from pathlib import Path
import statistics
import re
import datetime
import sys

lab = Path(__file__).resolve().parent
effects = ['horizontal','diagonal','trail','zoom','tangent','gaussian']

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

if not __debug__:
    raise RuntimeError('Assertions required')
data = {'date': str(datetime.date.today()), 'sha256': {}, 'results': {}}
reuse = '--reuse' in sys.argv
ids = (3,4) if reuse else range(6)
files = ['Blur.hlsl','generate.py','build.ps1','measure.ps1','report.py']
if reuse:
    files.extend(['Reuse.hlsl','reuse.ps1'])
for p in [lab/n for n in files] + [
        Path(f'{e}-{i}.dxil') for e in ids for i in range(5) if e==5 or i!=1] + [Path('probe.cpp'),Path('probe.exe')]:
    data['sha256'][p.name] = sha(p)
for w,h in [(257,131),(3840,2160),(7680,4320)]:
    results = data['results'][w] = {}
    for e in ids:
        name = effects[e]
        paths = ['twoPass','rowsOnly','stripe'] if e==5 else ['expanded','reuse' if reuse else 'shared','pair']
        p = Path(f'{w}-{e}.txt')
        data['sha256'][p.name] = sha(p)
        log = re.sub(r'\x1b\[[0-9;]*m','',p.read_text())
        assert 'DILIGENT ENGINE: ERROR' not in log.upper()
        lines = log.splitlines()
        gpu,x,y = next(l for l in lines if l.startswith('gpu ')).rsplit(' ',2)
        assert (int(x),int(y))==(w,h) and gpu==data.setdefault('gpu',gpu)
        assert [l for l in lines if l.startswith('match ')]==[f'match {i} {w*h}' for i in (0,2,3,4)]
        result = results[name] = {'matchedPixelsPerVariant':w*h}
        if w==257:
            continue
        rows = [list(map(float,l.split()[1:])) for l in lines if l.startswith('frame ')]
        assert [r[:2] for r in rows]==[[j,i] for j in range(2) for i in range(50)]
        assert all(len(r)==5 and all(math.isfinite(x) and x>0 for x in r[2:]) for r in rows)
        runs = result['runsMeanP95ms'] = []
        for start in (0,50):
            run = {}
            for i,key in enumerate(paths):
                v = sorted(r[i+2] for r in rows[start:start+50])
                run[key] = [statistics.mean(v),v[47]]
            runs.append(run)
        result['candidates'] = [k for k in paths[1:] if all(
            run[k][i]<run[paths[0]][i] for i in (0,1) for run in runs)]
        print(w,name,*[round(statistics.mean(r[k][0] for r in runs),4) for k in paths],result['candidates'])
Path('results.json').write_text(json.dumps(data,indent=2)+'\n',newline='\n')
