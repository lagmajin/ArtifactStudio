import csv
import math
import statistics as st
import sys


def read(path):
    data={}
    with open(path,newline='') as stream:
        for row in csv.DictReader(stream):
            w,code,m,r,f,mode,ms,size,history=row.values()
            key=int(w),code,int(m),int(r),int(f),int(mode)
            val=float(ms),int(size),int(history)
            if key in data or not 0<val[0]<math.inf or val[1]<0:
                raise ValueError(row)
            data[key]=val
    if len(data)!=468:
        raise ValueError('missing rows')
    for w in (1920,3840):
        for code,m,r in [('CMBGU',1,4),('CMBWBGU',2,4),('CMBWBGU',0,4),
                         ('MCWUBWG',3,19),('BGUCM',4,4),('CMBW',1,4)]:
            result=[]
            for mode in range(3):
                rows=[data[w,code,m,r,f,mode] for f in range(13)]
                if len(set(v[1] for v in rows))!=1:
                    raise ValueError('unexpected storage change')
                times=[a[0] for a in rows[1:]]
                result.append((rows[0][0],st.mean(times),st.median(times),max(times),rows[-1][1]))
            yield w,code,m,result


if __name__=='__main__':
    for w,chain,m,results in read(sys.argv[1]):
        print(w,chain,m,'first, mean, p50, p95, bytes')
        for i,s in enumerate(results):
            gain=100*(1-s[2]/results[0][2])
            print(i,*(round(v,3) for v in s),round(gain,2),gain>0 and s[3]<=1.1*results[0][3])
