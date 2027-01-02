from compare_live import dxc,identity
from test_draw import *
import hashlib,time,json
folder=out.parent/'ring'
folder.mkdir(exist_ok=True)
def build(api,bits,check=False):
    d=folder/(api+str(bits))
    d.mkdir(exist_ok=True)
    flags=['-d-version='+v for v in ['Ring','Live','Fusion','AsyncHDR','HDR',api.upper()]+(['Half'] if bits==16 else [])+(['CheckGPU'] if check else [])]
    run(ldc,'-O2','-singleobj',*flags,'-of='+str(d/('check.exe' if check else 'ring.exe')),
        *[lab/(m+'.d') for m in ['ring','persistent','shadercache','compute',api,'tex'+api,'asynchdr','hdrpool','residency']],
        'dxgi.lib','d3d12.lib' if api=='dx' else sdk/'Lib/vulkan-1.lib',cwd=d)
    return d
def generator():
    obj=folder/'gen.obj'
    run(ldc,'-betterC','-O2','-c','-singleobj','-d-version=Live','-of='+str(obj),lab/'fusion.d',lab/'rendergraph.d')
    run(link,'/subsystem:console','/out:'+str(folder/'gen.exe'),obj,
        'libcmt.lib','libvcruntime.lib','libucrt.lib','kernel32.lib')
def sources(d,bits,mode):
    d.mkdir(exist_ok=True,parents=True)
    for chain,name in [('mons','stale'),('osmn','cancel'),('snmo','latest')]:
        run(folder/'gen.exe',str(bits),'fuse',chain,cwd=d)
        shutil.copyfile(d/'1.hlsl',d/(name+'.hlsl'))
    run(folder/'gen.exe',str(bits),mode,'nmso',cwd=d)
    profiles=np.ones((3,8),dtype='<f4')
    profiles[:,6]=[.5,.75,1.]
    profiles.tofile(d/'profiles.bin')

def field(log,k):
    return float(re.search(k+r' ([0-9.]+)',log)[1])

def invoke(d,api,bits,key,mode,phase,cache,label,check=False):
    n=5 if d.name=='split' else 2
    opts=env.copy()
    opts['LAB_SHADER_CACHE']=str(cache)
    opts.pop('VK_INSTANCE_LAYERS',None)
    if check and api=='vk':opts.update(VK_INSTANCE_LAYERS='VK_LAYER_KHRONOS_validation',VK_LAYER_VALIDATE_SYNC='1')
    ref=mode=='ref'
    cmd=[folder/'reference.exe',api,str(bits),str(n),str(phase)] if ref else [
        d.parent/('check.exe' if check else 'ring.exe'),dxc(api),key,mode,str(phase),str(n)]
    path=d/'result.raw'
    path.unlink(missing_ok=True)
    r=sp.run(cmd,cwd=d,env=opts,capture_output=True,timeout=120)
    log=(r.stdout+r.stderr).decode(errors='replace')
    (d/(label+'.log')).write_text(log,encoding='utf8')
    if r.returncode or any(x in log for x in ['VUID-','SYNC-HAZARD','Validation Error','Diligent Engine: ERROR']):
        raise RuntimeError(d,label,r.returncode,log[:500],log[-280:])
    if mode=='prepare':return log
    if path.stat().st_size!=3840*2160*4*(bits//8):raise ValueError('size')
    with path.open('rb') as f:sha=hashlib.file_digest(f,'sha256').hexdigest()
    ms=[float(v)/(3 if ref else 1) for v in re.findall(r'(?:pair|gpu)_ms ([0-9.]+)',log)]
    if len(ms)!=24 or min(ms)<=0:raise ValueError(log)
    row=dict(gpu=ms,pso=field(log,'pso'),local=field(log,'local')/2**20,sha=sha)
    if not ref:
        for k in ['setup','restored','bytes','shader','dxc','hits']:row[k]=field(log,k)
    if mode=='edit':
        if 'generation 3 canceled 2 rejected 1' not in log:raise ValueError(log)
        row['frames']=field(log,'frames')
    print(d.parent.name,d.name,label,sha[:10],round(np.median(ms),4),flush=True)
    return row

def verify(d,bits,phase):
    img=np.memmap(d/'result.raw',mode='r',dtype='<f'+str(bits//8),shape=(2160,3840,4))
    if not np.isfinite(img).all() or img[:,:,:3].min()>=0 or img.max()<=1:raise ValueError('HDR')
    k=np.arange(3840+2160*17)
    a=np.where(k%4==3,1.,k%4/4.).astype('f4')
    for i in range(4):
        src=((k+13+31*i)%5).astype('f4')*.25*[.5,.75,1][phase]
        a=src+(1-src)*a
        if bits==16:
            h=a.astype('f2')
            a=np.where(h>a,np.nextafter(h,np.float16(0)),h).astype('f4')
    for y in range(2160):
        if not np.array_equal(img[y,:,3],a[17*y:17*y+3840]):raise ValueError(('alpha',y,phase))

def main():
    generator()
    reference(fusion=True,live=True,ring=True)
    device=sp.check_output(['nvidia-smi','--query-gpu=uuid,driver_version','--format=csv,noheader'])
    report={}
    for bits in [16,32]:
        expected={}
        for api in ['dx','vk']:
            base=build(api,bits)
            build(api,bits,True)
            key=identity(api)+hashlib.sha256(device).hexdigest()
            group=report[base.name]={}
            for variant in ['fuse','split']:
                d=base/variant
                sources(d,bits,variant)
                n=2 if variant=='fuse' else 5
                cache=d/('cache-'+str(time.time_ns()))
                rows=group[variant]={}
                def sample(label,mode,phase,check=False):
                    row=invoke(d,api,bits,key,mode,phase,cache,label,check)
                    if phase not in expected:
                        verify(d,bits,phase)
                        expected[phase]=row['sha']
                    if row['sha']!=expected[phase]:raise ValueError((label,row['sha'],expected[phase]))
                    rows[label]=row
                    return row
                prep=invoke(d,api,bits,key,'prepare',0,cache,'prepare')
                rows['compile']=field(prep,'dxc')
                if api=='vk':
                    for i in range(n):run(sdk/'Bin/spirv-val.exe','--target-env','vulkan1.0',d/f'{i}.bin')
                for phase in range(3):
                    for mode in (['ref','run'] if phase==1 else ['run','ref']):
                        label=mode+str(phase)
                        row=sample(label,mode,phase)
                        if mode=='run' and (row['restored']!=(n if phase else 0) or row['hits']!=n):raise ValueError(row)
                sample('validation','run',0,True)
                if variant=='fuse':
                    next(cache.glob('*.pso')).write_bytes(b'broken')
                    if sample('repair','run',0)['restored']!=1:raise ValueError('repair')
                    edit=invoke(d,api,bits,key,'edit',0,cache,'edit',True)
                    rows['edit']=edit
                    if edit['sha']==expected[0]:raise ValueError('stale')
                    prior=(d/'1.bin').read_bytes()
                    flags=['-spirv','-fspv-target-env=vulkan1.0'] if api=='vk' else ['-Gis']
                    run(dxc(api),*flags,'-E','main','-T','cs_6_0','latest.hlsl','-Fo','1.bin',cwd=d)
                    changed=invoke(d,api,bits,key,'ref',0,cache,'changed')
                    (d/'1.bin').write_bytes(prior)
                    if edit['sha']!=changed['sha']:raise ValueError('latest')
                (folder/'results.json').write_text(json.dumps(report,indent=2)+'\n')
            if len(set(expected.values()))!=3:raise ValueError('parameters')
if __name__=='__main__':main()
