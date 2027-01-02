from pathlib import Path
import os,sys,time,re,subprocess as sp,json
lab=Path(__file__).resolve().parent
root=lab.parents[1]
os.chdir(root/'out/build/x64-Debug-WideSlocTrial')
base=Path('ArtifactCore/CMakeFiles/ArtifactCore.dir')
out=Path('foundation-study')
out.mkdir(exist_ok=True)
ninja=Path('build.ninja').read_text()
names={'Utils/UniString':'Utils.String.UniString','Utils/Id':'Utils.Id','Image/ImageF32x4_RGBA':'Image.ImageF32x4_RGBA','Math/Vec':'Math.Vec'}
ldc=Path(os.environ['LOCALAPPDATA'])/'Programs/ldc2-1.43.0-windows-x64/bin/ldc2.exe'
qt=Path('C:/vcpkg/installed/x64-windows/debug')
os.environ['PATH']=str(qt/'bin')+';'+os.environ['PATH']
def run(cmd):
    t=time.perf_counter()
    if sp.call(cmd):sys.exit(1)
    return time.perf_counter()-t

def transform(k,a,mode):
    if mode=='current':return a
    if k=='UniString.ixx':
        a=a.replace('#include <utility>','').replace('#include <QString>','class QString;')
    if k=='Id.ixx':
        a=a[:a.index('#include')] + """#include <QHashFunctions>
#include <QString>
#include <boost/uuid/uuid.hpp>
""" + a[a.index('#include <cstring>'):]
    if k=='ImageF32x4_RGBA.ixx':
        a=a.replace('#include <QImage>','class QImage;').replace('#include <QString>','').replace('#include <opencv2/core/mat.hpp>','namespace cv { class Mat; }')
    if k=='Vec.ixx':
        a=a.replace('#include <glm/gtc/matrix_transform.hpp>','')
    if k=='UniString.cpp':
        a=a[:a.index('#include <iostream>')]+'#include <string>\n#include <utility>\n'+a[a.index('module Utils.String.'):]
        a=a.replace('import Utils.Convertor.String;','')
    if k=='ImageF32x4_RGBA.cpp':
        a=a[:a.index('#include <iostream>')]+"""#include <vector>
#include <memory>
#include <algorithm>
#include <cstdint>
#include <limits>
#include <utility>
#include <array>
#include <opencv2/core.hpp>
#include <opencv2/imgproc.hpp>
""" + a[a.index('#include <QImage>'):]
    if mode!='hybrid':return a
    if k=='Vec.ixx':
        a=a.replace('module;', 'module;\nextern "C" float labLength2(float,float,float);',1)
        a=a.replace('glm::length2(v)','labLength2(v.x,v.y,v.z)',1).replace('glm::length2(v)','labLength2(v.x,v.y,0.f)')
    if k=='UniString.cpp':
        a=a.replace('module;', 'module;\nextern "C" int labText(const unsigned short*,unsigned long long,const unsigned short*,unsigned long long);',1)
        a=re.sub(r'impl_->str_ ([!=<>]=?) other.impl_->str_;',r'labText(impl_->str_.utf16(),impl_->str_.size(),other.impl_->str_.utf16(),other.impl_->str_.size()) \1 0;',a)
    if k=='Id.cpp':
        a=a.replace('module;', 'module;\nextern "C" int labUuid(const unsigned char*,const unsigned char*);',1)
        a=a.replace('impl_->value_.is_nil()', '(labUuid(impl_->value_.data,nullptr)==0)')
        for op in ('==','<'):
            a=a.replace('impl_->value_ '+op+' other.impl_->value_;','labUuid(impl_->value_.data,other.impl_->value_.data) '+op+' 0;')
    if k=='ImageF32x4_RGBA.cpp':
        a=a.replace('module;', 'module;\nextern "C" void labSwap(float*,const float*);',1)
        a=a.replace('return FloatRGBA(pixel[2], pixel[1], pixel[0], pixel[3]);','float rgba[4]; labSwap(rgba,pixel.val); return FloatRGBA(rgba[0],rgba[1],rgba[2],rgba[3]);')
        a=re.sub(r'mat_\.ptr<cv::Vec4f>\(y\)\[x\] =\s*cv::Vec4f\(color.b\(\), color.g\(\), color.r\(\), color.a\(\)\);','float rgba[4]={color.r(),color.g(),color.b(),color.a()}; labSwap(mat_.ptr<cv::Vec4f>(y)[x].val,rgba);',a)
    return a

def build(mode):
    dest=out/mode
    dest.mkdir(exist_ok=True)
    objs=[];times={}
    def compile(n,ix,test=None):
        sub=('include/'+n+'.ixx' if ix else 'src/'+n+'.cpp')
        obj=base/(sub+'.obj')
        k=test or Path(sub).name
        start=ninja.index('build '+str(obj)+':')
        block=ninja[start:ninja.index('\n\n',start)]
        flags=' '.join(re.search('  '+j+' = (.*)',block)[1] for j in ['DEFINES','INCLUDES','FLAGS'])
        mm=Path(str(obj)+'.modmap').read_text()
        if test:
            src=root/'tests/ArtifactCore'/(test+'.cpp') if test!='foundation_test' else lab/'foundation_test.cpp'
            if test=='IdContractTest':
                # The existing test calls isValid(), which is absent even in current.
                source=src.read_bytes().replace(b'value.isValid()',b'static_cast<bool>(value)')
                src=dest/'IdContractTest.cpp'
                src.write_bytes(source)
            mm='\n'.join('-fmodule-file="'+f.stem+'='+str(f)+'"' for f in base.glob('*.pcm') if '-' not in f.stem)
        else:
            src=dest/k
            a=transform(k,(root/'ArtifactCore'/sub).read_bytes().decode('latin1').replace('\r\n','\n'),mode)
            if mode!='current' and k=='UniString.cpp':
                mm='\n'.join(l for l in mm.splitlines() if 'Utils.Convertor.String=' not in l)
            if 'verify' in sys.argv:
                assert src.read_bytes()==a.encode('latin1')
            else:src.write_bytes(a.encode('latin1'))
        for j in names.values():mm=mm.replace(str(base/(j+'.pcm')),str(dest/(j+'.pcm')))
        rsp=dest/(k+'.rsp')
        rsp.write_text(flags+' /I"'+str((root/'ArtifactCore'/sub).parent)+'" '+mm)
        target=dest/(k+'.obj')
        objs.append(target)
        if not test and 'verify' in sys.argv:return
        times[k]=run(['clang-cl','/nologo','/w','@'+str(rsp),'/c',src,'/Fo'+str(target)])
    for ix in [True,False]:
        for n in names:
            if ix or n!='Math/Vec':compile(n,ix)
    if mode=='hybrid':
        objs.append(dest/'foundation.obj')
        if 'verify' not in sys.argv:times['D']=run([ldc,'-betterC','-c','-g','-O0',lab/'foundation.d','-of='+str(objs[-1])])
    sizes={n:(dest/(j+'.pcm')).stat().st_size for n,j in names.items()}
    print(mode,sum(times.values()),sizes,times,flush=True)
    if 'verify' in sys.argv:
        for t in ['IdContractTest','MathVecTest','foundation_test']:compile('Utils/Id',False,t)
        exe=dest/'check.exe'
        run(['C:/Program Files/Microsoft Visual Studio/18/Community/VC/Tools/Llvm/x64/bin/lld-link.exe','/out:'+str(exe),'/libpath:'+str(qt/'lib'),*objs,'ArtifactCore/ArtifactCore.lib','Qt6Cored.lib','Qt6Guid.lib','opencv_core4d.lib','opencv_imgproc4d.lib','OpenImageIO_d.lib','OpenImageIO_Util_d.lib','gtest.lib','user32.lib','advapi32.lib','shell32.lib','ole32.lib','bcrypt.lib','/subsystem:console'])
        return sp.call([exe,'--gtest_brief=1','--gtest_output=json:'+str(dest/'test.json')])
    return dict(times=times,sizes=sizes,obj=sum(x.stat().st_size for x in objs))

modes=['current','clean','hybrid']
if 'bench' in sys.argv:
    rows=[]
    for j in range(3):
        rows.append({m:build(m) for m in modes[j:]+modes[:j]})
        (out/'results.json').write_text(json.dumps(rows,indent=2))
else:
    codes=[build(m) for m in modes if m in sys.argv or not set(modes).intersection(sys.argv)]
    if 'verify' in sys.argv:sys.exit(int(any(codes)))
