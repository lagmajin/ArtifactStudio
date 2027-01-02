from pathlib import Path
import os,sys,re,subprocess as sp,time,json
lab=Path(__file__).resolve().parent
root=lab.parents[1]
os.chdir(root/'out/build/x64-Debug-WideSlocTrial')
base=Path('ArtifactCore/CMakeFiles/ArtifactCore.dir')
out=Path('property-study')
ninja=Path('build.ninja').read_text()
qt=Path('C:/vcpkg/installed/x64-windows/debug')
os.environ['PATH']=str(qt/'bin')+';'+os.environ['PATH']
names={'Property/AbstractProperty':'Property.Abstract','Image/ImageF32x4_With_Cache':'Image.ImageF32x4RGBAWithCache','Audio/AudioSegment':'Audio.Segment'}
def compile_one(mode,n,ix=True,test=None):
    folder=out/mode
    folder.mkdir(exist_ok=True,parents=True)
    sub='include/'+n+'.ixx' if ix else 'src/'+n+'.cpp'
    target=base if not n.startswith('Audio/') else base.parent/'ArtifactCoreAudio.dir'
    obj=target/(sub+'.obj')
    start=ninja.index('build '+str(obj)+':')
    block=ninja[start:ninja.index('\n\n',start)]
    flags=' '.join(re.search('  '+j+' = (.*)',block)[1] for j in ['DEFINES','INCLUDES','FLAGS'])
    mm=Path(str(obj)+'.modmap').read_text()
    orig=root/'ArtifactCore'/sub
    src=folder/orig.name
    a=orig.read_bytes().decode('latin1').replace('\r\n','\n')
    if test:
        src=test
        mm='\n'.join('-fmodule-file="'+f.stem+'='+str(f)+'"' for f in [*base.glob('*.pcm'),base.parent/'ArtifactCoreAudio.dir/Audio.Segment.pcm'] if '-' not in f.stem)
        if test.name=='AbstractPropertyModulationTest.cpp': flags+=' /FIQVariant /FIoptional /FImemory'
    elif mode=='forward':
        a=a.replace('import Script.Expression.Evaluator;','').replace('export namespace ArtifactCore {','export namespace ArtifactCore {\nclass ExpressionEvaluator;',1)
        mm='\n'.join(l for l in mm.splitlines() if not ix or 'Script.Expression.Evaluator=' not in l)
    elif mode=='clean':
        if n.startswith('Property/'):
            if ix:
                a=a.replace('#include <QColor>','class QColor;').replace('import Math.Interpolate;','import Math.Interpolation.Types;')
                mm='\n'.join(l for l in mm.splitlines() if 'Math.Interpolate=' not in l)
            else:
                a=re.sub(r'#include <iostream>.*?#include <random>', '#include <iostream>\n#include <vector>\n#include <string>\n#include <map>\n#include <limits>\n#include <optional>\n#include <utility>\n#include <mutex>\n#include <shared_mutex>\n#include <string_view>',a,flags=re.S)
        elif n.startswith('Image/'):
            if ix:
                a=re.sub(r'#include <DiligentCore/Graphics/.*?\n','',a).replace('export module','namespace Diligent { struct ITextureView; struct IRenderDevice; struct IDeviceContext; }\nexport module')
            else:a=a.replace('module;','module;\n#include <DiligentCore/Graphics/GraphicsEngine/interface/DeviceContext.h>',1)
        else:a=a.replace('#include <utility>','')
    if not test:src.write_bytes(a.encode('latin1'))
    pcm=folder/(names[n]+'.pcm')
    mm=mm.replace(str(target/pcm.name),str(pcm))
    assert not ix or test or ('-fmodule-output="'+str(pcm)+'"') in mm
    rsp=folder/(src.name+'.rsp')
    rsp.write_text(flags+' /I"'+str(orig.parent)+'" '+mm)
    t=time.perf_counter()
    rc=sp.call(['clang-cl','/nologo','/w','@'+str(rsp),'/c',src,'/Fo'+str(folder/(src.name+'.obj'))])
    result=[mode,src.name,round(time.perf_counter()-t,4),pcm.stat().st_size if ix and not test and not rc else 0,rc]
    print(result)
    return result
prop=next(iter(names))
if 'forward' in sys.argv:
    if not compile_one('forward',prop)[-1]:compile_one('forward',prop,False)
if 'bench' in sys.argv:
    rows=[]
    for i in range(3):
        for mode in (['current','clean'] if i!=1 else ['clean','current']):
            for n in names:
                for ix in ([True] if n.startswith('Audio/') else [True,False]):
                    row=compile_one(mode,n,ix)
                    if row[-1]:sys.exit(1)
                    rows.append(row)
                    (out/'measure.json').write_text(json.dumps(rows))
if 'verify' in sys.argv:
    codes=[]
    for mode in ['current','clean']:
        folder=out/mode
        objs=[]
        for n,t in zip(names,['AbstractPropertyModulationTest.cpp','cache_test.cpp','AudioSegmentStandaloneTest.cpp']):
            source=lab/t if t=='cache_test.cpp' else root/'tests/ArtifactCore'/t
            if ("reuse" not in sys.argv or not (folder/(t+".obj")).exists()) and compile_one(mode,n,True,source)[-1]:sys.exit(2)
            objs.extend([folder/(t+'.obj'),folder/(Path(n).name+'.ixx.obj')])
            if not n.startswith('Audio/'):objs.append(folder/(Path(n).name+'.cpp.obj'))
        exe=folder/'check.exe'
        sp.run(['C:/Program Files/Microsoft Visual Studio/18/Community/VC/Tools/Llvm/x64/bin/lld-link.exe','/out:'+str(exe),'/libpath:'+str(qt/'lib'),*objs,'ArtifactCore/ArtifactCore.lib','ArtifactCore/ArtifactCoreEnvironment.lib','Qt6Cored.lib','Qt6Guid.lib','opencv_core4d.lib','opencv_imgproc4d.lib','OpenImageIO_d.lib','OpenImageIO_Util_d.lib','gtest.lib','user32.lib','advapi32.lib','shell32.lib','ole32.lib','bcrypt.lib','/subsystem:console'],check=True)
        codes.append(sp.call([exe,'--gtest_brief=1','--gtest_output=json:'+str(folder/'test.json')]))
    sys.exit(int(any(codes)))
