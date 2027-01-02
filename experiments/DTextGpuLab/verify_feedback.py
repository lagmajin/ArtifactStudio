from pathlib import Path
import numpy as np,json
root=Path(__file__).resolve().parents[2]/'output/d-gpu/feedback'
base={}
for api in ('dx','vk'):
    d=root/api
    data={s:json.loads((d/(s+'.json')).read_text()) for s in ('forward','seek','ideal')}
    for s,r in data.items():
        hashes=r['capture']
        assert len(hashes)==300 and hashes==base.setdefault(s,hashes)
        if s!='ideal':
            assert hashes==r['refcapture']
            if 'refearlycapture' in r:assert hashes==r['refearlycapture']
            for key in ('warm','refearly'):
                records=[r[key+i] for i in ('','2','3')]
                def row(t):
                    v=[np.mean(t['gpu']),np.percentile(t['gpu'],95),t['wall'],max(t['local'])]
                    if key=='warm':
                        b=np.array(t['batch'])
                        assert (b[:,6]<=b[:,7]).all() and b[:,8].sum()==(24 if s=='seek' else 0)
                        return v+[t['pso'],b[:,5].sum()/2**20,b[0,2],b[1:,2].sum(),b[1:,3].sum(),b[1:,4].sum(),t['initial'],b[1:,1].sum()]
                    return v+[t['pso']+t['newpso'],t['load_ms'],t['upload_ms']]
                print(api,s,key,*np.median([row(t) for t in records],0).round(3))
        for j in (0,14,15,30,45,90,105,149,150,299):
            a=np.fromfile(d/f'{s}{j}.raw','<f2').view('<u2')
            assert a.size==3840*2160*4
            assert (a & 0x7c00).max()<0x7c00 and a[::17].view('<f2').astype('f4').min()<0 and a[::17].view('<f2').astype('f4').max()>1
    p=np.fromfile(d/'seek.bin','<u4').reshape(300,2176,4)[:,2140,2]
    assert list(p[:150])==list(range(299,149,-1))
    assert [base['forward'][j] for j in p]==base['ideal']
    diff=[j for j in range(300) if base['ideal'][j]!=base['seek'][j]]
    assert diff==[j for j in range(300) if j//15 in (10,14,18)]
    a,b=[np.fromfile(d/f'{s}150.raw','<f2').astype('f4').reshape(-1,4) for s in ('seek','ideal')]
    err=np.abs(a-b)
    print(api,'changed',np.any(err!=0,axis=1).sum(),'MAE',err.mean(),'max',err.max(),'alpha max',err[:,3].max())
    print(api,'cold',data['forward']['cold']['dxc'],data['forward']['cold']['pso'])
