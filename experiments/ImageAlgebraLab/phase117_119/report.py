"""Compare measured distortion with *effect strength*, separately per channel."""
from pathlib import Path
import datetime
import hashlib
import json
import math
import re
import statistics

if not __debug__:
    raise RuntimeError("Assertions required")
lab=Path(__file__).resolve().parent
names=['exact16','exact32','exact8','linear90','cubic90','linear80','cubic80','linear50','cubic50']
budgets=[10,20,50,80,90]
report={'date':str(datetime.date.today()),'sha256':{},'results':{}}
def record(p):
    key=p.relative_to(lab).as_posix() if p.is_absolute() else p.name
    report['sha256'][key]=hashlib.sha256(p.read_bytes()).hexdigest()

for p in [lab/n for n in ('Cubic.hlsl','../phase114_116/Glow.hlsl','../phase114_116/generate.py','../phase108_110/quality.inc','generate.py','build.ps1','measure.ps1',
                          'report.py','../phase108_110/generate.py')]+[Path('probe.cpp'),Path('probe.exe')]:
    record(p)
for i in range(12):
    record(Path(f'{i}.dxil'))
for e,effect in enumerate(('two','four','six')):
    for w,h in ((257,131),(3840,2160),(7680,4320)):
        p=Path(f'{w}-{e}.txt')
        record(p)
        text=re.sub(r'\x1b\[[0-9;]*m','',p.read_text())
        assert 'DILIGENT ENGINE: ERROR' not in text.upper()
        lines=text.splitlines()
        gpu,x,y=next(l for l in lines if l.startswith('gpu ')).rsplit(' ',2)
        assert (int(x),int(y))==(w,h) and report.setdefault('gpu',gpu)==gpu
        quality=[list(map(float,l.split()[1:])) for l in lines if l.startswith('quality ')]
        assert [q[:2] for q in quality]==[[i,k] for i in range(9) for k in range(4)]
        assert all(len(q)==8 and all(math.isfinite(v) and v>=0 for v in q) for q in quality)
        rows=[list(map(float,l.split()[1:])) for l in lines if l.startswith('frame ')]
        if w!=257:
            assert [r[:2] for r in rows]==[[j,i] for j in range(2) for i in range(50)]
            assert all(len(r)==11 and all(math.isfinite(v) and v>0 for v in r[2:]) for r in rows)
        d=report['results'][f'{w}-{effect}']={}
        variants=d['variants']={}
        for i,name in enumerate(names):
            v=variants[name]={}
            qs=quality[i*4:i*4+4]
            assert all(q[2]==quality[k][2] for k,q in enumerate(qs))
            ratios=[math.sqrt(q[3]/q[2]) if q[2] else (None if q[3] else 0) for q in qs]
            v['relativeRGBA']=ratios
            v['peakRGBA']=[q[4] for q in qs]
            v['rmseRGBA']=[math.sqrt(q[3]/(w*h)) for q in qs]
            v['loss']=None if None in ratios else max(*ratios,qs[3][4])
            if i<3:
                assert v['loss']==0
            v['regions']={region:dict(pixels=int(q[5]),rmse=math.sqrt(q[6]/(4*q[5])) if q[5] else None,
                                      peak=q[7]) for region,q in zip(('border','hdr','transparent','line'),qs)}
            if w==257:
                continue
            runs=v['runsMeanP95ms']=[]
            for start in (0,50):
                values=sorted(r[i+2] for r in rows[start:start+50])
                runs.append([statistics.mean(values),values[47]])
            v['meanMs']=statistics.mean(r[0] for r in runs)
        if w==257:
            continue
        def cost(k):
            return variants[k]['meanMs']
        best=d['exact']=min(names[:3],key=cost)
        def faster(k):
            return all(a<b for row,ref in zip(variants[k]['runsMeanP95ms'],variants[best]['runsMeanP95ms'])
                       for a,b in zip(row,ref))
        d['selected']={}
        for budget in budgets:
            choices=[k for k in names[3:] if variants[k]['loss'] is not None
                     and variants[k]['loss']<=budget/100 and faster(k)]
            d['selected'][budget]=min([best]+choices,key=cost)
        d['timeBudgetMs']={}
        for limit in (4,8,16,33):
            choices=[k for k in names if variants[k]['loss'] is not None
                     and all(run[1]<=limit for run in variants[k]['runsMeanP95ms'])]
            d['timeBudgetMs'][limit]={b:min(
                (k for k in choices if variants[k]['loss']<=b/100),
                key=lambda k:(variants[k]['loss'],cost(k)),default=None) for b in budgets}
        print(w,effect,best,round(cost(best),4),d['selected'])
        print('loss% / ms',[(k,None if variants[k]['loss'] is None else round(100*variants[k]['loss'],1),
                             round(cost(k),4)) for k in names[3:]])
Path('results.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n',newline='\n')
