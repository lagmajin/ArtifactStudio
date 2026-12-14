"""Exact distinct unclamped point counts for the two spatially varying paths."""
from collections import Counter
from pathlib import Path
import json

def masks(length, denominator, span=1):
    counts = Counter()
    for start in range(0,length,span):
        union = 0
        for p in range(start,min(length,start+span)):
            speed = abs(2*p+1-length)*2048//denominator
            offsets = [(speed*i+1024)//2048 for i in range(9)]
            union |= sum((b!=a)<<i for i,(a,b) in enumerate(zip(offsets,offsets[1:])))
        counts[union] += 1
    return counts

def analyze(w,h,sx,sy):
    # Each axis is monotone. A new point occurs iff at least one axis changes.
    hist = Counter()
    for mx,nx in masks(w,max(w,h),sx).items():
        for my,ny in masks(h,max(w,h),sy).items():
            hist[1+2*(mx|my).bit_count()] += nx*ny
    total = sum(hist.values())
    assert total==((w+sx-1)//sx)*((h+sy-1)//sy)
    return dict(histogram=dict(sorted(hist.items())),
                mean=sum(n*k for k,n in hist.items())/total)

result = {w:{f'{x}x{y}':analyze(w,h,x,y) for x,y in [(1,1),(16,2),(32,1),(16,16)]}
          for w,h in [(257,131),(3840,2160),(7680,4320)]}
Path('footprint.json').write_text(json.dumps(result,indent=2)+'\n',newline='\n')
