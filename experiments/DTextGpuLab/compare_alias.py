from compare_graph import verify, inputs, out, reference, execute, build
from test_draw import env
import json
import re
import numpy as np
import cv2

folder=out.parent/'alias'
env.pop('DRAW_DISTINCT',None)
reference(graph=True,alias=True)
report={}
for api in ['dx','vk']:
    d=folder/api
    inputs(d,api=='vk',graph=True)
    refexe=folder/'reference.exe'
    log,ref=execute(refexe,d,'baseline')
    def validate(img):
        result=verify(ref,img)
        if result['max_error'] or result['sha256']!='81397a4419092545884b526a646e359063b17b421414d3b4bd1065b640a12c62':
            raise ValueError(result)
        return result
    validate(ref)
    for distinct in [False,True]:
        opts={'DRAW_DISTINCT':'1'} if distinct else {}
        if api=='vk':opts['VK_INSTANCE_LAYERS']='VK_LAYER_KHRONOS_validation'
        log,img=execute(build(api,check=True,graph=True,alias=True),d,'validation'+str(distinct),opts)
        if api=='dx' and ('DX validation enabled' not in log or 'ID3D12' in log):
            raise ValueError(log[:512])
        validate(img)
    exe=build(api,graph=True,alias=True)
    cases={'DiligentDebug':(refexe,{}),'distinct':(exe,{'DRAW_DISTINCT':'1'}),'alias':(exe,{})}
    report[api]={name:dict(local=[],profiles=[],gpu=[]) for name in cases}
    for i in range(6):
        names=list(cases)
        if i>=3:names.reverse()
        for name in names[i%3:]+names[:i%3]:
            binary,options=cases[name]
            log,img=execute(binary,d,f'{name}-{i}',options)
            row=report[api][name]
            row.update(validate(img))
            if name=='alias' and not i:
                if not cv2.imwrite(str(d/'preview.png'),img[:,:,[2,1,0]]):raise IOError()
            mem=int(re.search(r'local (\d+)',log)[1])
            if mem<=0:raise ValueError('DXGI')
            row['local'].append(mem)
            if binary==exe:
                slots,size=map(int,re.search(r'slots (\d+) reserved (\d+)',log).groups())
                if slots!=(2 if name=='alias' else 4):raise ValueError('slots')
                row['reserved']=size
            profiles=np.array([list(map(float,v.split())) for v in re.findall(r'profile ([^\r\n]+)',log)])
            gpu=list(map(float,re.findall(r'gpu_us ([0-9.]+)',log)))
            if profiles.shape!=(9,5) or not (profiles>0).all() or not np.allclose(profiles.sum(axis=1),gpu,atol=1e-7,rtol=0):
                raise ValueError(log[-512:])
            row['profiles'].extend(profiles.tolist())
            row['gpu'].extend(gpu)
    for name,row in report[api].items():
        print(api,name,row.get('reserved'),np.median(row['local'])/2**20,np.percentile(row['gpu'],[50,90]),np.median(row['profiles'],axis=0),flush=True)
    if report[api]['distinct']['reserved']!=2*report[api]['alias']['reserved']:raise ValueError(api)
(folder/'results.json').write_text(json.dumps(report,indent=2)+'\n')
