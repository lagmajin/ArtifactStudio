"""Read the sweep logs. Pass horizontal and vertical RMSE from run.py."""
from pathlib import Path
import sys
import re
import numpy as np

out=Path(__file__).resolve().parents[3]/'output/ImageAlgebraLab/phase148_152'
shapes=[(x,256//x) for x in range(1,257) if 256%x==0]
def calls(shape):
    x,y=shape
    return x*y+2*(x+y)

assert min(shapes,key=calls)==(16,16)
names=('independent','square','wide','wave','direct')
storage=(0,12*calls((16,16)),12*calls((32,8)),0,0)

def dominates(a,b):
    return all(x<=y for x,y in zip(a,b)) and a!=b

def report(errors,suffix=''):
    assert len(errors)==2 and all(np.isfinite(x) and x>=0 for x in errors)
    points={}
    for taps in (32,4):
        log=re.sub(r'\x1b\[[0-9;]*m','',(out/f'{taps}{suffix}.log').read_text(errors='replace'))
        samples=np.array([r.split()[3:] for r in log.splitlines() if r.startswith('frame ')],float)
        assert samples.shape==(60,5) and np.isfinite(samples).all() and np.all(samples>0)
        median,tail=np.percentile(samples,[50,95],axis=0)
        for i,name in enumerate(names):
            points[taps,name]=(float(median[i]),storage[i],max(errors) if taps==4 else 0.)
            print(taps,name,median[i],tail[i],storage[i],median[i]<median[0] and tail[i]<tail[0])
    for label,point in points.items():
        if not any(dominates(other,point) for other in points.values()):
            print('frontier',label,point)

if __name__=='__main__':
    errors=list(map(float,sys.argv[1:]))
    report(errors)
    if (out/'32-repeat.log').exists():
        report(errors,'-repeat')
