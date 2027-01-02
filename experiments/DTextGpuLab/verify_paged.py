from pathlib import Path
import hashlib,json
import numpy as np
root=Path(__file__).resolve().parents[2]/'output/d-gpu/paged'
meta=json.loads((root/'packing.json').read_text())
assert len(set(meta['inputs'].values()))==100
print('pack',meta['pack'])
for n in range(20):
    assert (root/f'page{n}.raw').stat().st_size==(3840*2160*8+99*2**21 if not n else 12*2**21)
gold=json.loads((root/'dx/results.json').read_text())['refcapture']
assert len(set(gold))==len(gold)==300
for api in ['dx','vk']:
    d=root/api
    r=json.loads((d/'results.json').read_text())
    for key in ['refcapture','refearlycapture','capture','aheadcapture']:
        assert r[key]==gold,(api,key)
    p=np.fromfile(d/'saved.bin','<u4').reshape(300,2176,4)
    assert np.array_equal(p[:,2140,0],np.arange(300)//15)
    for j in (0,14,15,149,150,299):
        pix=np.memmap(d/f'{j}.raw','<f2','r',shape=(2160,3840,4))
        assert hashlib.sha256(pix).hexdigest()==gold[j] and np.isfinite(pix).all() and pix.min()<0 and pix.max()>1
    assert len(set((d/f'{i}.bin').read_bytes() for i in range(3)))==3
    for mode in ('serial','async','ahead','ref','refearly'):
        rows=[r[mode+t] for t in ('','2','3')]
        vals=[]
        for a in rows:
            data=[np.mean(a['gpu']),np.percentile(a['gpu'],95),a['wall'],max(a['local'])]
            if 'batch' in a:
                b=np.array(a['batch'])
                assert b.shape==(20,6) and np.all(b[:,5]<=b[:,2]+1e-4)
                data.extend([a['initial'],b[0,1],b[0,2],*b[1:,1:].sum(axis=0),a['pso']])
            else:
                data.extend([a['load_ms'],a['upload_ms'],a['pso']+a['newpso']])
            vals.append(data)
        print('|'+api+'|'+mode+'|'+''.join(f'{v:.3f}|' for v in np.median(vals,axis=0)))
    print('compile',api,r['cold']['dxc'],r['cold']['pso'],'ref',r['ref']['pso']+r['ref']['newpso'],r['ref']['load_ms'],r['ref']['upload_ms'])
