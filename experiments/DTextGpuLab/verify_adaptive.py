from pathlib import Path
import json,hashlib
import numpy as np
root=Path(__file__).resolve().parents[2]/'output/d-gpu/adaptive'
r=json.loads((root/'results.json').read_text())
inputs=json.loads((root/'inputs.json').read_text())
assert len(set(inputs.values()))==len(inputs)==100
for name,digest in inputs.items():
    f=root/name
    assert f.stat().st_size==3840*2160*8
    with f.open('rb') as fp:assert hashlib.file_digest(fp,'sha256').hexdigest()==digest
gold=r['dx']['refcapture']
assert len(gold)==len(set(gold))==300
for api,row in r.items():
    assert row['capture']==row['refcapture']==row['refearlycapture']==row['futurecapture']==gold
    a=np.fromfile(root/api/'adaptive.bin','<u4').reshape(300,2176,4)
    layers=a[:,:100].view('<i4')
    mask=a[:,100:2140].reshape(300,34,60,4)
    dirty=np.zeros((300,34,60),bool)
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
    last=[None]*3
    for j in range(300):
        if j==240:last[2]=None
        slot=j%(2 if 60<=j<240 else 3)
        expected=np.ones((34,60),bool) if last[slot] is None else dirty[last[slot]+1:j+1].any(axis=0)
        assert np.array_equal(expected,mask[j,:,:,3]>>31),j
        last[slot]=j
    for j in (0,60,149,150,240,299):
        pic=np.memmap(root/api/f'{j}.raw','<f2','r',shape=(2160,3840,4))
        assert hashlib.sha256(pic).hexdigest()==gold[j]
        assert np.isfinite(pic).all() and pic.max()>1 and pic.min()<0
    for mode in ('cold','warm','future'):
        t=row[mode]
        assert len(t['pool'])==21 and t['pool'][-1][3]==t['pool'][-1][4]>0
        for j,needed,num,evict,rest,local in t['pool']:
            assert num>=needed and num==100-evict+rest
            assert num==(80 if 60<=j<240 else 100)
        if mode=='cold':continue
        print(api,mode,'resident and constrained',*(round(t['pool'][i][-1]/2**20,2) for i in (0,6)), 'restores',int(t['pool'][-1][4]))
        for i,stage in enumerate(t['pass']):
            if mode=='future' and i!=3:continue
            g=t[str(i)]
            assert min(g)>0 and len(g)==300
            print('|%s|%s %d|%.4f|%.4f|%.2f|%.2f|%d|'%(api,mode,i,np.mean(g),np.percentile(g,95),stage[1],stage[2],stage[3]))
    for mode in ('ref','refearly'):
        t=row[mode]
        print('|%s|%s|%.4f|%.4f|%.2f|—|0|'%(api,mode,np.mean(t['gpu']),np.percentile(t['gpu'],95),t['wall']))
    print('compile',row['cold']['shader'],row['warm']['shader'][-1],row['ref']['pso'],row['ref']['newpso'],row['ref']['local'])
