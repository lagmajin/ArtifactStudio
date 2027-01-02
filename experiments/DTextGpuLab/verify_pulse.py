from verify_predict import root,log,hashes,samples,number
import numpy as np,json,re,sys
dest=root/'pulse'
def run(api,mode,k):
    d=dest/api
    s=log(d,mode+str(k))
    a=samples(s)[:300]
    assert len(a)==300 and (a[:,1]>0).all()
    usage=np.array(re.findall(r'usage (\d+)',s),float)/2**20
    row=dict(wall=number(s,'wall'),gpu=a[:,1].mean(),p95=np.percentile(a[:,1],95),upload=a[:,0].sum(),pso=number(s,'pso'),init=number(s,'initial'),peak=usage.max(),end=usage[-1])
    if mode=='ref':
        row.update(host=number(s,'idle_ms'),transferHost=number(s,'upload'))
        return row
    t=np.array([line.split()[1:] for line in s.splitlines() if line.startswith('trace ')],float)[:300]
    assert len(t)==300 and np.all(t[:,7]<=t[:,9]) and not t[200:,7].any()
    overlap=sum(np.maximum(0,np.minimum(t[:,2],end)-np.maximum(t[:,1],begin)).sum() for begin,end in t[:,3:5] if end>begin)
    assert abs(overlap-float(s.split('intervals ')[1].split()[2]))<.05
    row.update(overlap=overlap,ratio=100*overlap/row['upload'],host=t[:,5:7].sum(),copyWait=t[:,6].sum(),load=number(s,'load_ms'),loads=number(s,'loads'),detail=number(s,'detailed'))
    if mode!='prior':row['qualityPrep']=number(s,'weights')
    if mode=='auto':
        assert 'remaining 0' in s
        z=list(map(int,re.search('early (.*)',s)[1].replace('ranked ','').replace('depth ','').replace('changes ','').split()))
        assert sum(z[3:6])==len(samples(s)) and z[1]>0 and z[2]>0
        row.update(peak=number(s,'peak')/2**20,early=z[1],one=z[3],two=z[4],three=z[5],settle=number(s,'settle'),frames=number(s,'frames'),burst=number(s,'uploads'))
    else:
        assert (d/(mode+str(k)+'.bin')).read_bytes()==(dest/'dx/priorcapture.bin').read_bytes()
    return row
def verify():
    base=hashes(dest/'dx','priorcapture')
    assert len(base)==300
    output={}
    for api in ['dx','vk']:
        d=dest/api
        for mode in ['capture','priorcapture','refcapture']:assert hashes(d,mode)==base
        for mode in ['time','prior','ref','auto']:
            rows=[run(api,mode,k) for k in (1,2,3)]
            output[api+mode]=rows
            print(api,mode,' '.join('%s=%.3f'%(name,np.median([r[name] for r in rows])) for name in rows[0]))
        for name in ['cold','priorcapture']:print(api,name,re.search('compiler .*',log(d,name))[0])
        if 'speed' not in sys.argv:
            cap=hashes(d,'autocapture')
            assert len(cap)>300 and cap[:300]==hashes(d,'refautocapture')
            assert cap[-1]==hashes(root/'scrub'/api,'refquality')[-1]
            print(api,'adaptive match, settled',len(cap)-300)
    (dest/'metrics.json').write_text(json.dumps(output,indent=2))
if __name__=='__main__':verify()
