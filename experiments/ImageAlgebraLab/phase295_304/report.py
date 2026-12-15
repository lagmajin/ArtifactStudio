"""Strict validation of the trial grid; no extrapolation from missing policies."""
import csv
import sys
import statistics as st
import math
from collections import defaultdict

matrix = {
    'CM':(4,4,9),'CMBGU':(2,4,10),'CMBWBGU':(3,8,8),'BGUCM':(0,4,10),
    'WCMBGU':(1,17,10),'CMBWCM':(4,27,9),'BGU':(2,4,9),'CMBW':(1,2,10)
}


def expected(code):
    names={'control'}
    if code in ('CM','CMBGU','BGUCM','WCMBGU','CMBWCM'):
        names.add('cm')
    if 'BGU' in code:
        names.update(('dense','split-glow'))
        if 'cm' in names:
            names.add('cm+dense')
    if 'CMBW' in code:
        names.add('split-warp')
    return names


def read(path):
    samples=defaultdict(dict)
    meta={}
    with open(path,newline='') as stream:
        for rec in csv.DictReader(stream):
            w,h,m,k,r,name,sel,j,ms,pred,us,peak = rec.values()
            w,h,m,r,sel,j,peak=map(int,(w,h,m,r,sel,j,peak))
            ms,pred,us=map(float,(ms,pred,us))
            material,radius,count=matrix[k]
            key=w,k,name
            if (w not in (640,1280,2048,3840) or h!=w*9//16 or m!=material or r!=radius
                    or name not in expected(k) or sel not in (0,1) or j not in range(1,count+1)
                    or not all(math.isfinite(t) and t>0 for t in (ms,pred,us))
                    or j in samples[key] or peak<0):
                raise ValueError(rec)
            samples[key][j]=ms
            info=sel,pred,us,peak
            if meta.setdefault(key,info)!=info:
                raise ValueError('changing prediction')
    for w in (640,1280,2048,3840):
        for code,(_,_,n) in matrix.items():
            data={}
            chosen=[]
            for name in sorted(expected(code)):
                key=w,code,name
                if len(samples[key])!=n:
                    raise ValueError(('missing samples',key))
                val=sorted(samples[key].values())
                sel,pred,us,peak=meta[key]
                if sel:
                    chosen.append(name)
                data[name]=(st.mean(val),st.median(val),val[math.ceil(.95*n)-1],pred,us,peak)
            if len(chosen)!=1:
                raise ValueError(('ambiguous',w,code))
            yield w,code,chosen[0],data


def report(path):
    old=[]; new=[]; times=[]; errors=[]; improvements=[]
    print('width chain selected best mean p50 p95 control_p50 best_p50 us excess_pct gain_pct')
    for w,code,name,data in read(path):
        a,m,t,p,u,_=data[name]
        best=min(data,key=lambda k:data[k][1])
        b=data[best][1]
        c=data['control'][1]
        times.append(u)
        old.append(100*(c/b-1))
        new.append(100*(m/b-1))
        improvements.append(100*(1-m/c))
        errors.append(abs(p-m)/m*100)
        print(w,code,name,best,*(round(v,3) for v in (a,m,t,c,b,u,new[-1],improvements[-1])))
    print('avg excess control/model, worst excess, max us, median absolute percentage error, wins/losses')
    print(*(round(v,3) for v in (st.mean(old),st.mean(new),max(new),max(times),st.median(errors))),
          sum(x>0 for x in improvements),sum(x<0 for x in improvements))


if __name__=='__main__':
    report(sys.argv[1])
