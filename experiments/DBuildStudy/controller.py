from pathlib import Path
import os,sys,re,time,subprocess as sp,json
lab=Path(__file__).resolve().parent
root=lab.parents[1]
os.chdir(root/'out/build/x64-Debug-WideSlocTrial')
base=Path('Artifact/CMakeFiles/ArtifactAppRuntime.dir')
out=Path('controller-study')
out.mkdir(exist_ok=True)
ninja=Path('build.ninja').read_text()
mod='Artifact.Widgets.CompositionRenderController'
prefix='ArtifactCompositionRenderController'
names=['ChannelPresentation','MaskEditing','GizmoEditing','ViewportGeometry']
def source(n):
    return Path('src/Widgets/Render')/(prefix+n+'.cpp')
def original(n):
    return (root/'Artifact'/source(n)).read_text(encoding='utf-8-sig')
def settings(n):
    obj=base/(str(source(n))+'.obj')
    start=ninja.index('build '+str(obj)+':')
    block=ninja[start:ninja.index('\n\n',start)]
    flags=' '.join(re.search('  '+j+' = (.*)',block)[1] for j in ['DEFINES','INCLUDES','FLAGS'])
    return flags,Path(str(obj)+'.modmap').read_text()
def compile_unit(n,a,part=None,extra=(),use=None):
    dest=out/sys.argv[1]
    dest.mkdir(exist_ok=True)
    k=use or n
    src=dest/(k+'.cpp')
    src.write_text(a,encoding='utf8',newline='\n')
    flags,mm=settings(n)
    maps=dict()
    for i in [n,*extra]:
        for line in settings(i)[1].splitlines():
            if line.startswith('-fmodule-file='):maps[line.split('=')[1]]=line
    if part:
        pcm=dest/(mod+'-'+part+'.pcm')
        flags+=' -x c++-module -fmodule-output="'+str(pcm)+'"'
    if 'import :Operations;' in a:
        maps['Operations']='-fmodule-file="'+mod+':Operations='+str(out/'split'/(mod+'-Operations.pcm'))+'"'
    rsp=dest/(k+'.rsp')
    rsp.write_text(flags+' /I"'+str((root/'Artifact'/source(n)).parent)+'"\n'+'\n'.join(maps.values()))
    obj=dest/(k+'.obj')
    t=time.perf_counter()
    rc=sp.call(['clang-cl','/nologo','/w','@'+str(rsp),'/c',src,'/Fo'+str(obj)])
    row=[k,rc,round(time.perf_counter()-t,3),pcm.stat().st_size if part and not rc else 0,obj.stat().st_size if not rc else 0]
    print(row,flush=True)
    (dest/(k+'.json')).write_text(json.dumps(row))
    return rc
if sys.argv[1]=='current':
    for n in sys.argv[2:] or names:
        if compile_unit(n,original(n),n):sys.exit(1)


def generate():
    pre=[]
    imports=[]
    declarations=[]
    implementations={}
    for n in names:
        a=original(n)
        head,rest=a.split('module '+mod+':'+n+';')
        uses,body=rest.split('namespace Artifact {',1)
        for line in head.splitlines():
            if line.startswith('#include') and line not in pre:pre.append(line)
        for line in uses.splitlines():
            if line.startswith('import ') and line not in imports:imports.append(line)
        body=body.rsplit('} // namespace Artifact',1)[0]
        # These four files use column-zero closing braces for free functions.
        chunks=re.split(r'(?m)(?<=\n\})(?=\n)',body)
        impl=[]
        for chunk in chunks:
            chunk=re.sub(r'(?m)^//.*$','',chunk).strip()
            if not chunk:continue
            while chunk.startswith(('struct ','enum ')):
                end=chunk.index('};')+2 if chunk.startswith('enum ') else chunk.index('\n};')+3
                declarations.append(chunk[:end])
                chunk=chunk[end:].strip()
            if not chunk:continue
            assert chunk.endswith('}'),chunk[:150]
            if not chunk.startswith('static '):
                sig,fun=chunk.split('{',1)
                declarations.append(sig.rstrip()+';')
                sig=re.sub(r'\s*=\s*(?:nullptr|false|true|-?[0-9.]+f?)\s*(?=[,)])','',sig)
                chunk=sig+'{'+fun
            impl.append(chunk)
        implementations[n]=head+'module '+mod+';\nimport :Operations;\n'+uses.replace('import '+mod+';','')+'namespace Artifact {\n'+'\n'.join(impl)+'\n}\n'
    hdr='module;\n#define QT_NO_KEYWORDS\n'+'\n'.join(pre)+'\nnamespace Diligent { struct ITextureView; }\nmodule '+mod+':Operations;\n'+'\n'.join(imports)+'\nnamespace Artifact {\n'
    return hdr+'\n'.join(declarations)+'\n}\n',implementations,hdr+'\n'.join(original(n).split('namespace Artifact {',1)[1].rsplit('} // namespace Artifact',1)[0] for n in names)+'\n}\n'
if sys.argv[1] in ['split','merged','show']:
    decl,impl,merged=generate()
    if sys.argv[1]=='show':
        (out/'decl.txt').write_text(decl,encoding='utf8')
    elif sys.argv[1]=='merged':
        sys.exit(compile_unit(names[-1],merged,'Operations',names,'Operations'))
    else:
        if len(sys.argv)==2 and compile_unit(names[-1],decl,'Operations',names,'Operations'):sys.exit(1)
        for n in sys.argv[2:] or names:
            if compile_unit(n,impl[n],None,names):sys.exit(1)
if sys.argv[1]=='consumer':
    probe='module;\n#define QT_NO_KEYWORDS\n#include <QPointF>\nmodule '+mod+';\nimport :Operations;\nnamespace Artifact {\n'
    for fn in ['drawViewportChannelOverlayImage','cubicBezierPoint','layerLocalPositionDeltaLengthSquared','motionPathAdaptiveSampleStep']:
        probe+='auto pointerTo'+fn+'() { return &'+fn+'; }\n'
    sys.exit(compile_unit(names[-1],probe+'}\n',None,names,'Consumer'))
if sys.argv[1]=='report':
    def symbols(file,kind):
        data=sp.check_output(['llvm-nm',file],text=True,errors='replace')
        return set(re.findall(r' '+kind+r' (\?\w+@Artifact@@Y\S+)',data))
    api=set()
    for mode in ['current','split']:
        group=names+(['Operations'] if mode=='split' else [])
        rows=[json.loads((out/mode/(k+'.json')).read_text()) for k in group]
        assert all(r[1]==0 for r in rows)
        print(mode,sum(r[2] for r in rows),sum(r[3] for r in rows)/2**20,sum(r[4] for r in rows))
        syms=set().union(*(symbols(out/mode/(k+'.obj'),'T') for k in group))
        print('external functions',len(syms))
        if api:assert api==syms,api^syms
        api=syms
    refs=symbols(out/'consumer/Consumer.obj','U')
    print('resolved references',len(refs&api))
    assert len(refs&api)==4
