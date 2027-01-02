from pathlib import Path
import re,numpy as np,json,hashlib
root=Path(__file__).resolve().parents[2]/'output/d-gpu/scrub'
results={}
base=None
def hashes(log):
    return re.findall(r'sha ([a-f0-9]{64})',log)
def metric(log,name):
    return float(re.search(r'\b'+name+r' ([0-9.]+)',log)[1])
def measure(s,ref):
    rows=np.array(re.findall(r'sample ([0-9.]+) ([0-9.]+) ([0-9.]+)',s),float)
    assert rows.shape==(300,3) and (rows[:,1]>0).all()
    usage=np.array(re.findall('budget ([0-9]+) usage ([0-9]+)',s),float)/2**20
    if not ref:
        assert 'requests 297 stale 65373 loads 6840 evictions 6584 detailed 35058' in s
        assert usage[1,1]>usage[2,1] and (usage[:,0]>0).all()
    return [metric(s,'wall'),rows[:,1].mean(),np.percentile(rows[:,1],95),rows[:,0].sum(),rows[:,2].sum(),usage[:,1].max(),usage[-1,1],metric(s,'pso'),metric(s,'initial'),metric(s,'upload' if ref else 'load_ms'),0 if ref else metric(s,'shrink')]
for api in ('dx','vk'):
    d=root/api
    def read(name):return re.sub(r'\x1b\[[0-9;]*m','',(d/(name+'.log')).read_text(errors='replace'))
    cap=hashes(read('capture'))
    assert len(cap)==300 and cap==hashes(read('refcapture'))
    if base is None:base=cap
    assert cap==base
    plan=np.fromfile(d/'plan.bin','<u4').reshape(300,504)
    assert (plan[:100,0]==np.arange(100)).all() and (plan[100:200,0]==np.arange(199,99,-1)).all()
    assert plan[150:,4:].max()<=128 and plan[:,4:].max()==256
    assert (d/'timed.bin').read_bytes()==(d/'plan.bin').read_bytes()
    for mode in ('time','reftime'):
        values=[measure(read(mode+str(i)),mode=='reftime') for i in (1,2,3)]
        m=np.median(values,0).round(3)
        print(api,mode,*m,'range',min(x[0] for x in values),max(x[0] for x in values))
        results[api+mode]=values
    print(api,re.search('compiler .*',read('cold2'))[0])
    q=hashes(read('refquality'))
    assert len(q)==12
    for idx,j in enumerate((0,99,149,150,201,299)):
        assert q[2*idx]==cap[j]
        if api=='vk':
            assert q==hashes((root/'dx/refquality.log').read_text())
            continue
        pair=[np.memmap(d/f'quality-{j}-{k}.raw','<f2','r',shape=(4320,7680,4)) for k in (0,1)]
        total=peak=changed=0
        for y in range(0,4320,120):
            a,b=[v[y:y+120].astype('f4') for v in pair]
            assert np.isfinite(a).all() and np.isfinite(b).all()
            err=np.abs(a-b)
            total+=err.sum(dtype='f8')
            peak=max(peak,err.max())
            changed+=np.count_nonzero((err!=0).any(axis=2))
        print(j,changed,total/(4320*7680*4),peak)
(root/'stats.json').write_text(json.dumps(results,indent=2))
