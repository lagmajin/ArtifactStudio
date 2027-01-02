from pathlib import Path
import hashlib,json,re
import numpy as np

root=Path(__file__).resolve().parents[2]/'output/d-gpu/stream'
inputs=json.loads((root/'inputs.json').read_text())
assert len(set(inputs.values()))==len(inputs)==100
for path,digest in inputs.items():
    raw=(root/path).read_bytes()
    assert len(raw)==524288 and hashlib.sha256(raw).hexdigest()==digest
results=json.loads((root/'results.json').read_text())
gold=results['dxref']['capture']
assert len(gold)==len(set(gold))==300 and len(results)==10
for key,row in results.items():
    assert row['capture']==gold,key
    a,b=row['run'],row['run2']
    g=np.array([a['gpu'],b['gpu']])
    assert g.shape==(2,300) and np.isfinite(g).all() and g.min()>0
    stats=[g.mean(),np.median(g),np.percentile(g,95),max(a['local']+b['local'])]
    stats.extend((a[k]+b[k])/2 for k in ['pso','newpso'])
    print('|'+key+'|'+''.join(f'{x:.3f}|' for x in stats))
for api in ('dx','vk'):
    d=root/api/'indirect'
    assert (d/'profiles.bin').read_bytes()==(root/api/'early/profiles.bin').read_bytes()
    a=np.fromfile(d/'profiles.bin','<u4').reshape(300,2176,4)
    layers=a[:,:100].view('<i4')
    mask=a[:,100:2140].reshape(300,34,60,4)
    dirty=np.zeros((300,34,60),bool)
    dirty[0]=True
    x=np.arange(60)[None,None,:]*64
    y=np.arange(34)[None,:,None]*64
    for n in range(1,100):
        left=layers[:,n,0,None,None]
        top=layers[:,n,1,None,None]
        cover=(x+64>left)&(x<left+256)&(y+64>top)&(y<top+256)
        assert np.array_equal(cover,(mask[:,:,:,n//32]>>(n%32))&1)
        change=np.any(layers[1:,n]!=layers[:-1,n],axis=1)
        if n>=96:change[149]=True
        dirty[1:]|=(cover[1:]|cover[:-1])&change[:,None,None]
    history=dirty.copy()
    for age in (1,2):history[age:]|=dirty[:-age]
    assert np.array_equal(history,mask[:,:,:,3]>>31)
    assert int(history.sum())==results[api+'indirect']['cold']['touched']
    for j in (0,149,150,299):
        a=np.memmap(d/f'{j}.raw','<f2','r',shape=(2160,3840,4))
        assert np.isfinite(a).all() and a.max()>1 and a.min()<0
        assert hashlib.sha256(a).hexdigest()==gold[j]
    log=(d/'indirect_capture.log').read_text(errors='ignore')
    assert int(re.search('fallback ([0-9]+)',log)[1])>=3
    c=results[api+'indirect']['cold']
    assert c['overlap']>0 and c['delta']>0 and c['fallback']<150
    print(api,'tiles',history.sum(),'cold',*[c[k] for k in ('dxc','pso','delta','newpso','edit','overlap','fallback')])
