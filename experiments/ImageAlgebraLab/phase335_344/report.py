import csv
import math
import statistics as st
import sys


def read(path):
    data={}
    with open(path,newline='') as stream:
        for row in csv.DictReader(stream):
            w,code,k,fixed,f,a,b,dirty,rendered,threads,work,kept=row.values()
            key=int(w),code,int(k),int(fixed),int(f)
            values=float(a),float(b),int(dirty),int(rendered),int(threads),int(work),int(kept)
            if key in data or not all(0<x<math.inf for x in values[:2]) or not 0<=int(dirty)<=int(rendered)<=int(w)*9//16:
                raise ValueError(row)
            data[key]=values
    if len(data)!=450:
        raise ValueError('trial count')
    for w in (1920,3840):
        cases=[('CMBWBGU',k,1) for k in (0,1,2,3,4,6)]
        cases.extend([('CMBWBGU',k,0) for k in (2,5)])
        cases.append(('CMBGU',2,0))
        for code,k,fixed in cases:
            runs=[data[w,code,k,fixed,i] for i in range(25)]
            if runs[0][3]!=w*9//16:
                raise ValueError('initial frame incomplete')
            def summarize(col):
                s=sorted(row[col] for row in runs[1:])
                return st.mean(s),st.median(s),s[22]
            yield w,code,k,fixed,summarize(0),summarize(1),summarize(3)[1],runs[-1][-1]


if __name__=='__main__':
    for w,code,k,fixed,a,b,rows,kept in read(sys.argv[1]):
        print(w,code,k,fixed,*(round(x,4) for x in (*a,*b)),rows,kept,round(a[1]/b[1],2),
              b[1]<a[1] and b[2]<=1.1*a[2])
