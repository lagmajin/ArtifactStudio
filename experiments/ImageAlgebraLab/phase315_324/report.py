import csv
import math
import statistics as st
import sys


def read(path):
    data={}
    with open(path,newline='') as stream:
        for row in csv.DictReader(stream):
            w,code,m,r,f,bands,size,rows,ms=row.values()
            key=int(w),code,int(m),int(r),int(f),int(bands)
            val=float(ms),int(size),int(rows)
            if key in data or not 0<val[0]<math.inf or min(val[1:])<0:
                raise ValueError(row)
            data[key]=val
    if len(data)!=624:
        raise ValueError('trial count')
    for w in (1920,3840):
        for code,m,r in [('CMBGU',1,4),('CMBWBGU',2,4),('CMBWBGU',0,4),
                         ('MCWUBWG',3,19),('BGUCM',4,4),('CMBW',1,4)]:
            result=[]
            for n in (1,2,4,8):
                records=[data[w,code,m,r,f,n] for f in range(13)]
                if len({row[1:] for row in records})!=1:
                    raise ValueError('inconsistent storage')
                times=[a[0] for a in records[1:]]
                result.append((n,st.mean(times),st.median(times),max(times),*records[-1][1:]))
            yield w,code,m,result


if __name__=='__main__':
    for w,chain,m,results in read(sys.argv[1]):
        print(w,chain,m,'threads mean p50 p95 bytes rows speedup duplicate% gate')
        for n,a,b,c,size,rows in results:
            first=results[0]
            print(n,round(a,3),round(b,3),round(c,3),size,rows,round(first[2]/b,3),
                  round(100*(rows/first[-1]-1),2),b<first[2] and c<first[3])
