"""Run in x64 VS Developer PowerShell. No changes to the product build."""
import argparse, re
import hashlib
import json
import subprocess as sp
import statistics
import numpy as np
from test_draw import env, inputs, out, reference, Path
from build_draw import build, package

def execute(exe, folder, label, options=None, fail=False):
    settings=env.copy()
    for key in ['DRAW_VK_INSTANCE','DRAW_VK_DEVICE','DRAW_VK_LIST','VK_INSTANCE_LAYERS']:
        settings.pop(key,None)
    settings.update(options or {})
    ref=exe.name=='reference.exe'
    target=folder/('reference.raw' if ref else 'native.raw')
    target.unlink(missing_ok=True)
    cmd=[exe,folder.name] if ref else [exe]
    proc=sp.run(cmd,cwd=folder,env=settings,timeout=90,capture_output=True)
    text=(proc.stdout+proc.stderr).decode(errors='replace')
    (folder/(label+'.log')).write_text(text,encoding='utf8')
    if fail:
        if proc.returncode!=1 or target.exists():raise RuntimeError(label+' was not rejected safely')
        return text,None
    if proc.returncode or any(s in text for s in ('VUID-','Validation Error','Diligent Engine: ERROR')):
        raise RuntimeError(f'{label} failed ({proc.returncode}), inspect {folder}')
    return text,np.fromfile(target,'u1').reshape(540,960,4)

def check(reference_image,image):
    delta=np.abs(image.astype('i2')-reference_image)
    if delta.max()>1:raise ValueError(f'image difference {delta.max()}')
    for x,y in [(306,150),(610,159),(172,409),(372,409),(572,409),(772,409)]:
        if image[y,x,3]<30:raise ValueError('missing primitive')
    if image[0,0].any() or image[150,480,3]<=210:raise ValueError('background or blend')
    return dict(max_error=int(delta.max()),different_pixels=int((delta!=0).any(axis=2).sum()),
                sha256=hashlib.sha256(image).hexdigest())

def options_test(api,d,ref,agility):
    if api=='dx':
        log,img=execute(build(api,check=True),d,'validation')
        if 'DX validation enabled' not in log or 'ID3D12' in log:raise ValueError(log[:900])
        check(ref,img)
        if agility:
            base,v=package(agility)
            log,img=execute(build(api,agility),d,'agility')
            if f'Agility{v}\\D3D12Core.dll' not in log:raise ValueError(log)
            check(ref,img)
        try: package(d/'no-sdk')
        except ValueError:pass
        else:raise ValueError('missing package accepted')
    else:
        exe=build(api)
        validation={'VK_INSTANCE_LAYERS':'VK_LAYER_KHRONOS_validation'}
        log,img=execute(exe,d,'validation',validation)
        check(ref,img)
        key='DRAW_VK_DEVICE'
        log,img=execute(exe,d,'budget',{**validation,key:'+VK_EXT_memory_budget,?VK_MISSING_test,-VK_KHR_maintenance1',
            'DRAW_VK_INSTANCE':'+VK_EXT_debug_utils'})
        for msg in ['enabled VK_EXT_debug_utils','heap0 budget=','skipped VK_MISSING_test','disabled VK_KHR_maintenance1']:
            if msg not in log:raise ValueError(msg)
        check(ref,img)
        log,img=execute(exe,d,'off',{**validation,key:'-VK_EXT_memory_budget'})
        if 'heap0 budget=' in log:raise ValueError('budget not disabled')
        check(ref,img)
        for name,k,val in [('required',key,'+VK_MISSING_test'),
                          ('conflict',key,'+VK_EXT_memory_budget,-VK_EXT_memory_budget'),
                          ('instance','DRAW_VK_INSTANCE','+VK_MISSING_test')]:
            execute(exe,d,name,{k:val},fail=True)
        try:
            inputs(d,True,reflect=True)
            log,img=execute(exe,d,'reflection',validation)
            for ext in ('VK_GOOGLE_hlsl_functionality1','VK_GOOGLE_user_type'):
                if 'shader enabled '+ext not in log:raise ValueError(log)
            execute(exe,d,'reflection-disabled',{key:'-VK_GOOGLE_user_type'},fail=True)
            check(ref,img)
        finally:
            inputs(d,True)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--agility',type=Path)
    args=parser.parse_args()
    reference()
    report={}
    for api in ('dx','vk'):
        d=out/api
        inputs(d,api=='vk')
        refexe=out/'reference.exe'
        log,ref=execute(refexe,d,'baseline')
        print(api,check(ref,ref),flush=True)
        options_test(api,d,ref,args.agility)
        cases={'DiligentDebug':refexe,'D_O0':build(api,opt='-O0'),'D_O2':build(api)}
        samples={name:[] for name in cases}
        report[api]={}
        for i in range(6):
            names=list(cases)
            if i>=3:names.reverse()
            names=names[i%3:]+names[:i%3]
            for name in names:
                log,img=execute(cases[name],d,f'{name}-{i}')
                report[api][name]=check(ref,img)
                values=[float(v)/32 for v in re.findall(r'batch ([0-9.]+)',log)]
                if len(values)!=9:raise ValueError(log[:512])
                samples[name].extend(values)
        for name,v in samples.items():
            stats=dict(median_ms=statistics.median(v),minimum_ms=min(v),maximum_ms=max(v),
                       p90_ms=float(np.percentile(v,90)))
            print(api,name,stats,flush=True)
            report[api][name].update(**stats,ms_per_frame=v)
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':
    main()
