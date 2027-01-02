import hashlib
from verify_pulse import *
for api in ('dx','vk'):
 d=dest/api
 scores=[]
 for j in (0,99,149,150,201,299):
    paths=[d/f'frame-{j}.raw',root/'scrub'/api/f'quality-{j}-1.raw']
    a,b=[np.memmap(p,'<f2','r',shape=(4320,7680,4)) for p in paths]
    assert hashlib.sha256(a).hexdigest()==hashes(d,'autocapture')[j]
    total=peak=0
    for y in range(0,4320,180):
        e=np.abs(a[y:y+180].astype('f4')-b[y:y+180].astype('f4'))
        total+=e.sum(dtype='f8');peak=max(peak,e.max())
    scores.append(total/a.size)
    print(api,j,scores[-1],peak)
 assert np.isfinite(scores).all()
 print(api,'MAE',np.mean(scores))
