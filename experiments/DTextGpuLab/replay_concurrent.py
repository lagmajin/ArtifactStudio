from compare_concurrent import *
from verify_predict import hashes
for api in ['dx','vk']:
    d=dest/api
    trial=min((1,2,3),key=lambda i: abs(float(re.search('wall ([0-9.]+)',(d/f'time{i}.log').read_text())[1])-np.median([float(re.search('wall ([0-9.]+)',(d/f'time{k}.log').read_text())[1]) for k in (1,2,3)])))
    q=d/'replay'
    q.mkdir(exist_ok=True)
    for f in ('fine.raw','coarse.raw'):
        if not (d/f).exists():os.link(dest/f,d/f)
    shutil.copyfile(d/f'time{trial}.bin',q/'plan.bin')
    shutil.copyfile(d/'ref.bin',q/'ref.bin')
    run(folder/'reference.exe',api,'16','1','2',cwd=q,log=q/'quality.log')
    assert hashes(q,'quality')[1::2]==hashes(folder/api,'refquality')[1::2]
    errors=[]
    for j in [0,99,149,150,201,299]:
        data=[np.memmap(q/f'quality-{j}-{k}.raw','<f2','r',shape=(4320,7680,4)) for k in (0,1)]
        error=0
        for y in range(0,4320,240):
            a,b=[v[y:y+240].astype('f4') for v in data]
            error+=np.abs(a-b).sum(dtype='f8')
        errors.append(float(error/(7680*4320*4)))
    print(api,trial,errors,np.mean(errors))
