from pathlib import Path
import os,sys,time,re,subprocess as sp,json
lab=Path(__file__).resolve().parent
root=lab.parents[1]
os.chdir(root/'out/build/x64-Debug-WideSlocTrial')
base=Path('ArtifactCore/CMakeFiles/ArtifactCore.dir')
out=Path('frame-study')
out.mkdir(exist_ok=True)
ninja=Path('build.ninja').read_text()
names='Rate Position Offset Time Range'.split()
ldc=Path(os.environ['LOCALAPPDATA'])/'Programs/ldc2-1.43.0-windows-x64/bin/ldc2.exe'
qt=Path('C:/vcpkg/installed/x64-windows/debug')
os.environ['PATH']=str(qt/'bin')+';'+os.environ['PATH']
def run(cmd):
 t=time.perf_counter()
 if sp.call(cmd):sys.exit(1)
 return time.perf_counter()-t
def port(a):
 a=re.sub(r' const std::int64_t safeFallback.*?std::llround\(fps\)\)\);',' return frameScale(fps, fallback);',a,flags=re.S)
 for x,y in [('frame()','delta'),('value()','frames'),('value()','other.value()'),('impl_->frame','frames'),('impl_->start_','frames'),('impl_->end_','frames')]:
  for sign,fn in [('+','frameAdd'),('-','frameSub')]:
   a=a.replace(x+' '+sign+' '+y,fn+'('+x+','+y+')')
 for x,y in [('end_ - start_','frameSub(end_,start_)'),('value() * multiplier','frameMul(value(),multiplier)'),('value() / divisor','frameDiv(value(),divisor)'),('frame >= impl_->start_ && frame <= impl_->end_','frameContains(impl_->start_,impl_->end_,frame)'),('!(impl_->end_ < other.start() || impl_->start_ > other.end())','frameOverlap(impl_->start_,impl_->end_,other.start(),other.end())'),('static_cast<double>(impl_->frame) / fps','frameSeconds(impl_->frame,fps)'),('static_cast<int64_t>(std::llround(seconds * fps))','frameFromSeconds(seconds,fps)'),('static_cast<double>(value()) / rate.framerate()','frameSeconds(value(),rate.framerate())')]:
  a=a.replace(x,y)
 return a.replace('module;',"""module;
extern "C" {
long long frameScale(double,long long);
long long frameAdd(long long,long long);
long long frameSub(long long,long long);
long long frameMul(long long,long long);
long long frameDiv(long long,long long);
int frameContains(long long,long long,long long);
int frameOverlap(long long,long long,long long,long long);
double frameSeconds(long long,double);
long long frameFromSeconds(double,double);
}""",1)
def build(mode):
 dest=out/mode
 dest.mkdir(exist_ok=True)
 objs=[];times={}
 def compile(n,ix,test=None):
  sub=('include/Frame/Frame'+n+'.ixx' if ix else 'src/Frame/Frame'+n+'.cpp')
  obj=base/(sub+'.obj')
  k=test or Path(sub).name
  start=ninja.index('build '+str(obj)+':')
  block=ninja[start:ninja.index('\n\n',start)]
  flags=' '.join(re.search('  '+j+' = (.*)',block)[1] for j in ['DEFINES','INCLUDES','FLAGS'])
  mm=Path(str(obj)+'.modmap').read_text()
  if test:
   src=root/'tests/ArtifactCore'/(test+'.cpp') if test!='main' else lab/'main.cpp'
   if test=='FrameRateContractTest':flags+=' /FIQJsonObject'
   mm='\n'.join('-fmodule-file="'+f.stem+'='+str(f)+'"' for f in base.glob('*.pcm') if '-' not in f.stem)
  else:
   src=dest/k
   a=(root/'ArtifactCore'/sub).read_bytes().decode('latin1').replace('\r\n','\n')
   if ix and mode!='current':
    a=re.sub(r'#include <(QtCore/QString|QtCore/QJsonObject|unordered_map|unordered_set|type_traits|QString|utility)>\n','',a)
    if n in ['Rate','Range']:a=a.replace('export module','class QString; class QJsonObject;\nexport module')
   if not ix and mode=='hybrid':a=port(a)
   if 'verify' in sys.argv:
    if src.read_bytes()!=a.encode('latin1'):raise ValueError('Rebuild '+str(src))
   else:src.write_bytes(a.encode('latin1'))
  for j in names:mm=mm.replace(str(base/('Frame.'+j+'.pcm')),str(dest/('Frame.'+j+'.pcm')))
  rsp=dest/(k+'.rsp')
  rsp.write_text(flags+' /I"'+str(root/'ArtifactCore/include/Frame')+'" '+mm)
  target=dest/(k+'.obj')
  objs.append(target)
  if not test and 'verify' in sys.argv:return
  times[k]=run(['clang-cl','/nologo','/w','@'+str(rsp),'/c',src,'/Fo'+str(target)])
 for ix in [True,False]:
  for n in names:compile(n,ix)
 if mode=='hybrid':
  objs.append(dest/'frame.obj')
  if 'verify' not in sys.argv:times['D']=run([ldc,'-betterC','-c','-g','-O0',lab/'frame.d','-of='+str(objs[-1])])
 sizes={n:(dest/('Frame.'+n+'.pcm')).stat().st_size for n in names}
 print(mode,sum(times.values()),sizes,times)
 result=dict(times=times.copy(),sizes=sizes)
 if 'bench' not in sys.argv:
  for test in ['FrameTimeTest','FrameRateContractTest','FrameRateStorageScaleTest','main']:compile('Time',False,test)
  exe=dest/'check.exe'
  run(['C:/Program Files/Microsoft Visual Studio/18/Community/VC/Tools/Llvm/x64/bin/lld-link.exe','/out:'+str(exe),'/libpath:'+str(qt/'lib'),*objs,'ArtifactCore/ArtifactCore.lib','Qt6Cored.lib','gtest.lib','user32.lib','advapi32.lib','shell32.lib','ole32.lib','/subsystem:console'])
  with (dest/'test.log').open('wb') as log:
   rc=sp.call([exe,'--gtest_brief=1','--gtest_output=json:'+str(dest/'test.json')],stdout=log,stderr=sp.STDOUT)
  print(mode,'test exit',rc)
  return rc
 return result
modes=['current','clean','hybrid']
if 'bench' in sys.argv:
 rows=[]
 for j in range(3):
  rows.append({m:build(m) for m in modes[j%3:]+modes[:j%3]})
  (out/'results.json').write_text(json.dumps(rows,indent=2))
else:
 codes=[build(m) for m in modes if m in sys.argv or not set(modes).intersection(sys.argv)]
 sys.exit(max(codes))
