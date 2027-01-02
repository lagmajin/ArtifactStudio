from pathlib import Path
import hashlib,json,re
import numpy as np

base=Path(__file__).resolve().parents[2]/'output/d-gpu/tiles'

def verify_plan(d):
    a=np.fromfile(d/'profiles.bin','<i4').reshape(300,2176,4)
    layer=a[:,:100].astype('i8')
    assert np.array_equal(layer[:,:88],np.broadcast_to(layer[0,:88],(300,88,4)))
    assert np.all(layer[:,96:,3]==np.arange(4))
    masks=a[:,100:2140].reshape(300,34,60,4).view('<u4')
    dirty=np.zeros((300,34,60),bool)
    dirty[0]=True
    x=np.arange(60)[None,None,:]*64
    y=np.arange(34)[None,:,None]*64
    for n in range(1,100):
        left=layer[:,n,0,None,None]
        top=layer[:,n,1,None,None]
        # Intersect half-open boxes independently of the generator's integer division.
        covers=(x+64>left)&(x<left+256)&(y+64>top)&(y<top+256)
        assert np.array_equal(covers,(masks[:,:,:,n//32]>>(n%32))&1)
        change=np.any(layer[1:,n]!=layer[:-1,n],axis=1)
        if n>=96:change[149]=True
        dirty[1:]|=(covers[1:]|covers[:-1])&change[:,None,None]
    if d.name=='full':dirty[:]=True
    assert np.array_equal(dirty,masks[:,:,:,3]>>31)
    print(d.parent.name,d.name,'tiles',dirty.sum())

def main():
    results=json.loads((base/'results.json').read_text())
    expected=results['dxfull']['refcapture']
    assert len(set(expected))==len(expected)==300
    for key,row in results.items():
        d=base/(key[:2]+'16')/key[2:]
        verify_plan(d)
        for mode in ('ref','ref2','run','run2','cold'):
            log=(d/(mode+'.log')).read_text(errors='replace')
            for tag in ('pso','newpso'):
                value=float(re.search(r'(?<!new)'+tag+r' ([0-9.]+)',log)[1])
                assert value>0
                assert row[mode][tag]==value
            assert len(row[mode]['gpu'])==300
        for mode in ('run','ref'):
            runs=[row[mode],row[mode+'2']]
            g=np.array([r['gpu'] for r in runs])
            metrics=[g.mean(),np.median(g),np.percentile(g,95),max(max(r['local']) for r in runs)]
            metrics.extend(np.mean([r[tag] for r in runs]) for tag in ('pso','newpso'))
            print('|'+key+'|'+mode+'|'+''.join(f'{x:.3f}|' for x in metrics))
        if d.name=='tile':
            for p in d.glob('[0-9]*.raw'):
                a=np.memmap(p,'<f2','r',shape=(2160,3840,4))
                assert hashlib.sha256(a).hexdigest()==expected[int(p.stem)]
                assert np.isfinite(a).all() and a.max()>1 and a.min()<0
        assert row['refcapture']==row['capture']==expected
    print('all frames verified')
if __name__=='__main__':main()
