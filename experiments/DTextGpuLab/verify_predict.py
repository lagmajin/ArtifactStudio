from pathlib import Path
import re,numpy as np,json,hashlib,sys
root=Path(__file__).resolve().parents[2]/'output/d-gpu'
def log(d,m):return re.sub(r'\x1b\[[0-9;]*m','',(d/(m+'.log')).read_text(errors='replace'))
def hashes(d,m):return re.findall('sha ([0-9a-f]{64})',log(d,m))
def number(s,name):return float(re.search(r'\b'+name+r' ([0-9.]+)',s)[1])
def samples(s):
    return np.array([list(map(float,line.split()[1:])) for line in s.splitlines() if line.startswith('sample ')])
def verify():
    base=None
    for api in ('dx','vk'):
        p=root/'predict'/api
        old=root/'scrub'/api
        a=hashes(p,'capture2')
        b=hashes(p,'refcapture')
        prev=hashes(old,'capture')
        ideal=hashes(old,'refquality')
        assert len(b)==len(prev)==300 and len(a)>300
        assert a[:300]==b and a[-1]==ideal[-1] and a==(base or a)
        base=a
        assert hashes(old,'refcapture')==prev
        print(api,'old matches',sum(i==j for i,j in zip(a,prev)),'settle',len(a)-300)
        plan=np.fromfile(p/'plan.bin','<u4').reshape(300,504)
        assert np.array_equal(plan[:,:2],np.fromfile(old/'plan.bin','<u4').reshape(300,504)[:,:2])
        assert plan[:,4:].max()<=1024 and plan[:4,4:].max()<=128
        data=samples(log(p,'capture2'))
        assert data[200:300,3].sum()==0 and data[-1,4]==0
        assert np.all(np.diff(data[299:,4])<0)
        print('loads/missing',[(x[:,3].sum(),x[:,4].sum()) for x in np.split(data,[100,200,300])])
        if api=='dx':
            for i,j in enumerate([0,99,149,150,201,299]):
                files=[p/f'frame-{j}.raw',old/f'quality-{j}-0.raw',old/f'quality-{j}-1.raw']
                arrays=[np.memmap(path,'<f2','r',shape=(4320,7680,4)) for path in files]
                sums=np.zeros(3);peaks=np.zeros(3)
                for y in range(0,4320,120):
                    new,past,truth=[v[y:y+120].astype('f4') for v in arrays]
                    for k,(x,z) in enumerate(((new,truth),(past,truth),(new,past))):
                        e=np.abs(x-z)
                        sums[k]+=e.sum(dtype='f8');peaks[k]=max(peaks[k],e.max())
                assert np.isfinite(sums).all()
                print(j,(sums/(7680*4320*4)).round(8),peaks)
def times():
    allrows={}
    for api in ('dx','vk'):
        d=root/'predict'/api
        print(api,'DXC',re.search('compiler .*',log(d,'cold'))[0],re.search('compiler .*',log(d,'prior1'))[0])
        for mode in ('time','prior','ref'):
            rows=[]
            for i in range(1,4):
                s=log(d,mode+str(i))
                data=samples(s)[:300]
                assert len(data)==300 and (data[:,1]>0).all()
                usage=np.array(re.findall('budget [0-9]+ usage ([0-9]+)',s),float)/2**20
                row=[number(s,'wall'),data[:,1].mean(),np.percentile(data[:,1],95),data[:,0].sum(),data[:,2].sum(),usage[0],usage[-1],number(s,'pso'),number(s,'initial'),number(s,'upload' if mode=='ref' else 'load_ms')]
                if mode=='time':
                    assert 'remaining 0' in s and data[200:,3].sum()==0
                    row.extend([number(s,'growth'),number(s,'settle')])
                rows.append(row)
            allrows[api+mode]=rows
            print(api,mode,*np.median(rows,0).round(3),np.array(rows)[:,0].round(1))
    (root/'predict/measurements.json').write_text(json.dumps(allrows,indent=2))
if __name__=='__main__':
    if 'timing' not in sys.argv:verify()
    if 'images' not in sys.argv:times()
