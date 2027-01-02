"""Run GPU timestamp comparison against Artifact's existing Diligent libraries."""
import json
import re
import statistics
import numpy as np
from test_draw import inputs, out, reference
from build_draw import build
from compare_draw import execute, check

def verify(ref, image):
    result=check(ref,image)
    tiles=[image[320:480,90+i*200:240+i*200] for i in range(4)]
    if len({tile.tobytes() for tile in tiles})!=4:
        raise ValueError('nonuniform texture selection failed')
    return result

def main():
    folder=out.parent/'graph'
    reference(graph=True)
    report={}
    for api in ['dx','vk']:
        d=folder/api
        inputs(d,api=='vk',graph=True)
        refexe=folder/'reference.exe'
        log,ref=execute(refexe,d,'baseline')
        print(api,verify(ref,ref),flush=True)
        options={'VK_INSTANCE_LAYERS':'VK_LAYER_KHRONOS_validation'} if api=='vk' else {}
        validation=build(api,check=True,graph=True)
        text,img=execute(validation,d,'validation',options)
        if api=='dx' and ('DX validation enabled' not in text or 'ID3D12' in text):
            raise ValueError(text[:512])
        if api=='vk':
            execute(validation,d,'disabled',{'DRAW_VK_DEVICE':'-VK_EXT_descriptor_indexing'},fail=True)
        verify(ref,img)
        cases={'DiligentDebug':refexe,'D_O0':build(api,opt='-O0',graph=True),
               'D_O2':build(api,graph=True)}
        samples={name:[] for name in cases}
        report[api]={}
        for i in range(6):
            names=list(cases)
            if i>=3:names.reverse()
            names=names[i%3:]+names[:i%3]
            for name in names:
                log,img=execute(cases[name],d,f'{name}-{i}')
                report[api][name]=verify(ref,img)
                values=[float(v) for v in re.findall(r'gpu_us ([0-9.]+)',log)]
                if len(values)!=9 or min(values)<=0:raise ValueError(log[-512:])
                samples[name].extend(values)
        for name,v in samples.items():
            stats=dict(median_us=statistics.median(v),minimum_us=min(v),maximum_us=max(v),
                       p90_us=float(np.percentile(v,90)))
            print(api,name,stats,flush=True)
            report[api][name].update(**stats,gpu_us_per_frame=v)
    (folder/'results.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':
    main()
