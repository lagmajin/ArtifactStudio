from verify_predict import root,log,hashes,number,samples
import numpy as np,json,sys,hashlib
dest=root/'concurrent'
def images(api):
    d=dest/api
    old=root/'predict'/api
    truth=root/'scrub'/api
    a=hashes(d,'capture')
    assert a[:300]==hashes(d,'refcapture') and len(a)>300
    assert a[-1]==hashes(truth,'refquality')[-1]
    s=samples(log(d,'capture'))
    assert s[-1,4]==0 and s[200:300,3].sum()==0
    assert len(a)==len(s)
    print(api,'restored',len(a)-300,'previous same',sum(x==y for x,y in zip(a,hashes(old,'capture2'))))
    results=[]
    for i,j in enumerate([0,99,149,150,201,299]):
        files=[d/f'frame-{j}.raw',old/f'frame-{j}.raw',truth/f'quality-{j}-1.raw']
        arrays=[np.memmap(path,'<f2','r',shape=(4320,7680,4)) for path in files]
        assert hashlib.sha256(arrays[0]).hexdigest()==a[j]
        total=np.zeros(2);peak=np.zeros(2)
        for y in range(0,4320,120):
            new,previous,reference=[v[y:y+120].astype('f4') for v in arrays]
            for k,x in enumerate((new,previous)):
                err=np.abs(x-reference)
                total[k]+=err.sum(dtype='f8');peak[k]=max(peak[k],err.max())
        assert np.isfinite(total).all()
        results.append((total/(7680*4320*4)).tolist())
        print(api,j,results[-1],peak)
    print(api,'MAE',np.mean(results,0))
    return results
def metrics(api,mode,i):
    d=dest/api
    s=log(d,mode+str(i))
    a=samples(s)[:300]
    assert len(a)==300
    u=[int(x)/2**20 for x in __import__('re').findall('usage ([0-9]+)',s)]
    r=dict(wall=number(s,'wall'),gpu=a[:,1].mean(),p95=np.percentile(a[:,1],95),upload=a[:,0].sum(),
           initial=number(s,'initial'),pso=number(s,'pso'),vram=max(u),final=u[-1])
    if mode=='ref':
        r.update(wait=number(s,'idle_ms'),uploadHost=number(s,'upload'))
        return r
    t=np.array([x.split()[1:] for x in s.splitlines() if x.startswith('trace ')],float)[:300]
    assert len(t)==300 and (t[:,2]>t[:,1]).all()
    overlap=sum(np.maximum(0,np.minimum(t[:,2],end)-np.maximum(t[:,1],begin)).sum() for begin,end in t[:,3:5] if end>begin)
    assert abs(overlap-float(s.split('intervals ')[1].split()[2]))<.1
    r.update(overlap=overlap,ratio=100*overlap/r['upload'],drawWait=t[:,5].sum(),copyWait=t[:,6].sum(),
             wait=t[:,5:7].sum(),load=number(s,'load_ms'),settle=number(s,'settle'),frames=number(s,'frames'),detailed=number(s,'detailed'),loads=number(s,'loads'))
    if mode=='time':
        assert np.all(t[:,7]<=t[:,9]) and t[200:,7].sum()==0 and 'remaining 0' in s
        assert 'rejected 0' in s and ' 220 peak ' in s
        r.update(vram=number(s,'peak')/2**20,**dict(zip(('grow','free'),map(float,s.split('worker ')[1].split()[:2]))))
    return r
if __name__=='__main__':
    output={}
    for api in ['dx','vk']:
        d=dest/api
        if 'speed' not in sys.argv:output[api+'quality']=images(api)
        if 'images' in sys.argv:continue
        for mode in ['time','prior','ref']:
            rows=[metrics(api,mode,i) for i in (1,2,3)]
            output[api+mode]=rows
            print(api,mode,{k:round(float(np.median([r[k] for r in rows])),3) for k in rows[0]},[round(r['wall'],2) for r in rows])
        for m in ['cold','prior1']:print(api,log(d,m).split('compiler ')[1].splitlines()[0])
    (dest/('metrics.json' if 'speed' in sys.argv else 'quality.json' if 'images' in sys.argv else 'results.json')).write_text(json.dumps(output,indent=2))
