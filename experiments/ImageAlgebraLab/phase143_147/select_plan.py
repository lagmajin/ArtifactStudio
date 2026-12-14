"""Fit on the first timestamp block only, then score against full plans."""
import json
from pathlib import Path
import re
import numpy as np

def choose(edges, costs, budget):
    # State is the set of already written outputs. No overwrites.
    best={0:(0.,())}
    for mask in range(3):
        if mask not in best:
            continue
        total, path=best[mask]
        for i,edge in enumerate(edges):
            if edge['shared']>budget or mask & edge['mask']:
                continue
            dest=mask|edge['mask']
            candidate=(total+costs[i],path+(i,))
            if dest not in best or candidate<best[dest]:
                best[dest]=candidate
    return best[3]

def evaluate(folder,taps):
    edges=json.loads((folder/'edges.json').read_text())
    log=re.sub(r'\x1b\[[0-9;]*m','',(folder/f'{taps}.log').read_text(errors='replace'))
    rows=[s.split()[1:] for s in log.splitlines() if s.startswith('frame ')]
    assert [(int(r[0]),int(r[1])) for r in rows]==[(i,j) for i in range(2) for j in range(30)]
    data=np.array([r[2:] for r in rows],float)
    assert data.shape==(60,5) and np.isfinite(data).all() and np.all(data>0)
    costs=np.median(data[:30,[3,4,1,2]],axis=0)
    choices=[choose(edges,costs,b) for b in (0,3456)]
    print(taps,'fit',costs,'plans',choices)
    # The independently timed pair (column 0) is excluded from fitting.
    result=np.percentile(data[30:,:3],[50,95],axis=0)
    print('holdout',result)
    for _,path in choices:
        col={(0,1):0,(2,):1,(3,):2}[path]
        print(path,'beats independent',bool(np.all(result[:,col]<result[:,0])))

if __name__=='__main__':
    folder=Path(__file__).resolve().parents[3]/'output/ImageAlgebraLab/phase143_147'
    for taps in (4,32):
        evaluate(folder,taps)
