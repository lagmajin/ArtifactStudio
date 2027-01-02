from compare_live import identity,dxc
from test_draw import *
import hashlib,time,json
folder=out.parent/'scrub'
folder.mkdir(exist_ok=True)
def build(api):
    d=folder/api
    d.mkdir(exist_ok=True)
    shutil.copyfile(lab/'scrub.hlsl',d/'scrub.hlsl')
    flags=['-d-version='+v for v in ['Scrub','Adaptive','StreamGPU','Animation','Layers','Live','Fusion','AsyncHDR','HDR',api.upper(),'Half']]
    if 'debug' in sys.argv:flags.append('-d-version=CheckGPU')
    start=time.perf_counter()
    run(ldc,'-O2','-singleobj','-J'+str(lab),*flags,'-of='+str(d/'bench.exe'),
        *[lab/(m+'.d') for m in ['scrub','scrubdata','scrub'+api,'tilehash','stream'+api,'shadercache','compute',api,'tex'+api,'asynchdr','hdrpool','residency']],
        'bcrypt.lib','dxgi.lib','d3d12.lib' if api=='dx' else sdk/'Lib/vulkan-1.lib',cwd=d)
    print('build',api,time.perf_counter()-start,flush=True)
def bench(api,mode):
    d=folder/api
    opts=env.copy()
    opts['LAB_SHADER_CACHE']=str(d/('cache-final' if 'debug' not in sys.argv else 'cache-debug'))
    capture='capture' in mode
    if capture and api=='vk' and not mode.startswith('ref'):opts.update(VK_INSTANCE_LAYERS='VK_LAYER_KHRONOS_validation',VK_LAYER_VALIDATE_SYNC='1')
    cmd=[folder/'reference.exe',api,'16','1','2' if mode=='refquality' else str(int(capture))] if mode.startswith('ref') else [d/'bench.exe',dxc(api),identity(api),'capture' if capture else 'time']
    log=d/(mode+'.log')
    with log.open('wb') as f:
        r=sp.run(cmd,cwd=d,env=opts,stdout=f,stderr=sp.STDOUT,timeout=600)
    s=log.read_text(errors='replace')
    if r.returncode or any(w in s for w in ['VUID-','SYNC-HAZARD','Validation Error','Diligent Engine: ERROR']):
        raise RuntimeError(api,mode,r.returncode,s[:600],s[-300:])
    print(api,mode,[x for x in s.splitlines() if x.startswith(('initial ','wall ','requests ','budget ','dxc ','pso '))],flush=True)
    if capture:
        assert len(re.findall(r'sha ([0-9a-f]{64})',s))==300
    elif not mode.startswith('ref'):
        shutil.copyfile(d/'plan.bin',d/'timed.bin')
if __name__=='__main__':
    if 'fixtures' in sys.argv:
        run(ldc,'-d-version=Scrub','-O3','-of=fixture.exe',lab/'scrubfixture.d',lab/'miptiles.d',cwd=folder)
        run(folder/'fixture.exe',cwd=folder)
    if 'setup' in sys.argv:reference(fusion=True,live=True,tiles=True,scrub=True)
    for api in ('dx','vk'):
        if api not in sys.argv:continue
        if 'build' in sys.argv:build(api)
        for mode in sys.argv[1:]:
            if mode.startswith(('cold','time','capture','ref')):bench(api,mode)
