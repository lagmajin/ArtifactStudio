import csv
import statistics as st
import math
import sys

data={}
with open(sys.argv[1]) as f:
    for w,j,i,value in csv.reader(f):
        key=int(w),int(j),int(i)
        if key in data or not 0<float(value)<math.inf:
            raise ValueError(key)
        data[key]=float(value)
if len(data)!=48:
    raise ValueError('expected 48 samples')
for w in [1920,3840]:
    for mode in [0,1]:
        times=[data[w,j,mode] for j in range(1,13)]
        med=st.median(times)
        tail=max(times)
        print(w,('full','stream')[mode],*(round(v,3) for v in (st.mean(times),med,tail)))
        if mode==0:
            baseline,limit=med,1.1*tail
        else:
            print('reduction %.2f%%'%((1-med/baseline)*100),'candidate',med<baseline and tail<=limit)
