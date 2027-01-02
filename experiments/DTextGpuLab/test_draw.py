from pathlib import Path
import re,os,subprocess as sp,sys,shutil,struct
import numpy as np
lab=Path(__file__).resolve().parent
root=lab.parents[1]
out=root/'output/d-gpu/draw'
out.mkdir(exist_ok=True,parents=True)
sdk=Path(os.environ['VULKAN_SDK'])
b=root/'out/build/x64-Debug-WideSlocTrial'
ldc=shutil.which('ldc2') or Path(os.environ['LOCALAPPDATA'])/'Programs/ldc2-1.43.0-windows-x64/bin/ldc2.exe'
link=Path(os.environ['VSINSTALLDIR'])/'VC/Tools/Llvm/x64/bin/lld-link.exe'
env=os.environ.copy()
env['PATH']=str(b/'bin/Debug')+';'+str(b/'WinPixEventRuntime/bin/x64')+';C:/vcpkg/installed/x64-windows/debug/bin;'+env['PATH']
def run(*cmd,cwd=out,log=None):
    with open(log,'wb') if log else open(os.devnull,'wb') as f:
        sp.run(cmd,cwd=cwd,env=env,timeout=180,check=True,stdout=f if log else None,stderr=sp.STDOUT)
def reference(graph=False,alias=False,hdr=False,mixed=False,fusion=False,live=False,ring=False,layers=False,animation=False,tiles=False,stream=False,adaptive=False,paged=False,feedback=False,scrub=False):
    out_dir=out.parent/'scrub' if scrub else out.parent/'feedback' if feedback else out.parent/'paged' if paged else out.parent/'adaptive' if adaptive else out.parent/'stream' if stream else out.parent/'tiles' if tiles else out.parent/'animation' if animation else out.parent/'layers' if layers else out.parent/'ring' if ring else out.parent/'live' if live else out.parent/'fusion' if fusion else out.parent/'mixed' if mixed else out.parent/'async' if hdr else out.parent/'alias' if alias else out.parent/'graph' if graph else out
    out_dir.mkdir(exist_ok=True,parents=True)
    s=(b/'build.ninja').read_text(errors='ignore')
    def fields(key):
        m=re.search(r'^build [^:\n]*'+re.escape(key)+r':.*(?:\n  .*)+',s,re.M)
        return dict(re.findall('^  (\\w+) = (.*)',m[0].replace('$:',':').replace('$ ',' '),re.M))
    a=fields('DiligentDeviceManager.cpp.obj')
    l=fields('ArtifactUiTest.exe')
    (out_dir/'compile.rsp').write_text(a['DEFINES']+'\n'+a['INCLUDES']+'\n'+a['FLAGS']+'\n')
    extra=[]
    if alias or hdr or mixed or fusion:
        extra=[out_dir/'residency.obj','dxgi.lib']
        run(ldc,'-betterC','-O2','-c','-of='+str(extra[0]),lab/'residency.d')
    if tiles:
        extra += [out_dir/'tilehash.obj','bcrypt.lib']
        run(ldc,'-betterC','-O2',*(['-d-version=Scrub'] if scrub else []),'-c','-of='+str(out_dir/'tilehash.obj'),lab/'tilehash.d')
    run('V:/clang-sloc/build-wide-sloc/bin/clang-cl.exe','/nologo',*(['/DFEEDBACK'] if feedback else []),*(['/DPAGED'] if paged else []),*(['/DADAPTIVE'] if adaptive else []),*(['/DSTREAM'] if stream else []),*(['/DTILES'] if tiles else []),*(['/DANIMATION'] if animation else []),*(['/DLAYERS'] if layers else []),*(['/DRING'] if ring else []),*(['/DLIVE'] if live else []),*(['/DFUSION'] if fusion else []),*(['/DALIAS_TEST'] if alias else []),*(['/DGRAPH_TEST'] if graph else []),'/D_CRT_SECURE_NO_WARNINGS','@'+str(out_dir/'compile.rsp'),'/c',lab/('diligent_scrub.cpp' if scrub else 'diligent_mixed.cpp' if mixed else 'diligent_hdr.cpp' if hdr or fusion else 'diligent_draw.cpp'),'/Fo'+str(out_dir/'ref.obj'),cwd=b)
    libs=[x for x in re.findall(r'"[^"]+"|\S+',l['LINK_LIBRARIES']) if 'nvapi' in x.lower() or 'winpix' in x.lower() or 'DiligentEngine' in x or not any(c in x for c in '/\\')]
    (out_dir/'link.rsp').write_text(l['LINK_PATH']+'\n'+' '.join(libs))
    run(link,'/subsystem:console','/out:'+str(out_dir/'reference.exe'),out_dir/'ref.obj',*extra,'@'+str(out_dir/'link.rsp'),cwd=b)
def inputs(d,vk,reflect=False,graph=False):
    d.mkdir(exist_ok=True)
    y,x=np.mgrid[:128,:128]
    a=np.clip((60-np.hypot(x-63.5,y-63.5))*25,0,210)
    a[(x>50)&(x<76)&(y>30)&(y<80)]=60
    np.stack([x*2,255-y*2,220-x,a],axis=-1).astype('u1').tofile(d/'atlas')
    if graph:
        base=np.fromfile(d/'atlas','u1').reshape(128,128,4)
        for i,order in enumerate([(1,2,0),(2,0,1),(2,1,0)],1):
            base[:,:,[*order,3]].tofile(d/f'atlas{i}')
    uv=np.array([[0,0],[1,0],[0,1],[0,1],[1,0],[1,1]])
    np.vstack([np.column_stack([uv*[w,h]+[x,y],uv]) for x,y,w,h in
               [(222,12,310,278),(419,28,310,278),(56,293,232,232)]]).astype('f4').tofile(d/'vb')
    (d/'ib').write_bytes(struct.pack('<6H',0,1,2,2,1,5))
    (d/'cb').write_bytes(struct.pack('<4f',2/960,-2/540,-1,1))
    for stage in ['vs','ps']:
        flags=['-spirv','-fspv-target-env=vulkan1.0'] if vk else []
        
        if reflect and vk:flags.append('-fspv-reflect')
        run(sdk/'Bin/dxc.exe' if vk else Path(os.environ['WindowsSdkVerBinPath'])/'x64/dxc.exe','-T',stage+'_6_0','-E',stage+'Main',lab/('graph.hlsl' if graph else 'draw.hlsl'),*flags,'-Fo',d/(stage+'.bin'))
        if vk:run(sdk/'Bin/spirv-val.exe','--target-env','vulkan1.0',d/(stage+'.bin'))
if __name__=='__main__':
    reference()
    for api in ['dx','vk']:
        d=out/api
        inputs(d,api=='vk')
        run(out/'reference.exe',api,cwd=d,log=d/'ref.log')
