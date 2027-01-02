from roles import *
lab=c.lab
bench=study/'ports'
bench.mkdir(exist_ok=True)
changes={
 'Frame':('constexpr float fallbackFovDegrees = 45.0f;', 'constexpr float fallbackFovDegrees = 46.0f;'),
 'Overlay':('constexpr int maxLabelsPerAxis = 24;', 'constexpr int maxLabelsPerAxis = 25;'),
 'Input':('constexpr float kHandleHitSize = 16.0f;', 'constexpr float kHandleHitSize = 17.0f;'),
 'Lifecycle':('constexpr quint64 kPreviewPipelineColorTargetCount = 4;', 'constexpr quint64 kPreviewPipelineColorTargetCount = 5;')}
def changed(k,s):
    x,y=changes[k]
    assert s.count(x)==1,(k,s.count(x))
    return s.replace(x,y)
if sys.argv[1]=='prev':
    for k in changes:
        n='Frame' if k=='Overlay' else k
        s=generate(n)
        assert s==(study/'roles'/(n+'.cpp')).read_text(encoding='utf8')
        run('ports','Old'+k,changed(k,s),['Impl',*clients])
ldc=Path(os.environ['LOCALAPPDATA'])/'Programs/ldc2-1.43.0-windows-x64/bin/ldc2.exe'
def compileD(edit=False):
    src=(lab/'controller_math.d').read_text()
    name='ChangeD' if edit else 'Math'
    if edit:src=src.replace('16 * 1024','17 * 1024')
    f=bench/(name+'.d')
    f.write_text(src,newline='\n')
    obj=f.with_suffix('.obj')
    t=time.perf_counter()
    sp.run([ldc,'-betterC','-c','-g','-O0',f,'-of='+str(obj)],check=True)
    row=[name,0,round(time.perf_counter()-t,3),0,obj.stat().st_size]
    print(row,flush=True)
    f.with_suffix('.json').write_text(json.dumps(row))
abi={
'Frame':'float crcCacheScale(float,float,int);',
'Overlay':'void crcOutline(float,float,float,float,float,float*);',
'Input':'void crcDrag(double,double,float,float,float*);',
'Lifecycle':'void crcForward(float,float,float*);'}
def calc(role,s):
    if role not in abi:return s
    def sub(begin,end,text):
        nonlocal s
        i=s.index(begin)
        j=s.index(end,i)
        s=s[:i]+text+'\n'+s[j:]
    if role=='Frame':
        sub('      constexpr int compositionCacheMaxPixels','      compositionCacheSize = QSize','      compositionCacheScale = crcCacheScale(cw,ch,effectivePreviewDownsample);')
    if role=='Input':
        sub('    const float currentAngle = std::atan2(\n        static_cast<float>(currentVector.y()', '    for (const auto &snapshot', '''    float drag[3];
    crcDrag(currentVector.x(), currentVector.y(), draggingMotionPathGroupStartAngle_,
            draggingMotionPathGroupStartRadius_, drag);
    const float scale = drag[0];''')
        s=s.replace('std::cos(angleDelta)','drag[1]').replace('std::sin(angleDelta)','drag[2]')
    if role=='Overlay':
        sub('    const float cosAngle = std::cos(angle);\n    const float sinAngle', '      outline.emplace_back(canvasPoint.x', '''    float xy[66];
    crcOutline(cursorViewport.x,cursorViewport.y,radius,roundness,angle,xy);
    std::vector<Detail::float2> outline;
    outline.reserve(33);
    for (int i = 0; i <= 32; ++i) {
      const auto canvasPoint = renderer_->viewportToCanvas({xy[2*i],xy[2*i+1]});''')
    if role=='Lifecycle':
        i=s.index('QVector3D ControllerRuntime::viewportNavigationForwardVector')
        j=s.index('    constexpr float kPi',i)
        s=s[:j]+'''    float direction[3];
    crcForward(yawDegrees,pitchDegrees,direction);
    return QVector3D(direction[0],direction[1],direction[2]);
'''+s[s.index('  }',j):]
    return s.replace('namespace Artifact {','extern "C" '+abi[role]+'\nnamespace Artifact {',1)
# Split consecutive members only where their set of users changes.
roles['Frame']=['FrameExecution']
roles['Overlay']=['Overlays']
original=generate
def body(k):
    s=original(k)
    if k=='Overlay':
        # Overlays belongs to the Frame family and needs its detail declarations.
        assert 'drawViewportOverlayPass' in s
    s=calc(k,s)
    return s[:s.index('struct PrivateDeviceToolsState')],s[s.index('ControllerRuntime& operations(CompositionRenderControllerImpl*);'):]
fragments={k:body(k) for k in roles}
def tokens(s):return set(re.findall(r'\b\w+_\b',re.sub(r'//[^\n]*','',s)))
uses={k:tokens(b) for k,(_,b) in fragments.items()}
regions=[]
nested=''
commonNames=[]
for i,j in zip(p,p[1:]):
    b=span(i,j-1)
    if b in methods:continue
    if re.match(r'  (?:struct |enum class |static constexpr )',b):
        nested+=b
        commonNames.append(re.search(r'(?:struct |enum class |static constexpr \w+ )(\w+)',b)[1])
        continue
    keys=tokens(b.split(';')[0])-{'groundGridLabelRadius_'}
    assert keys,(i,b)
    audience=tuple(k for k in roles if k=='Lifecycle' or keys&uses[k] or 'hostWidget_' in keys or 'gizmoSessionEnding_' in keys)
    section=next(n for end,n in bounds.items() if i<=end)
    if not regions or regions[-1][:2]!=[section,audience] or keys&{'hostWidget_','gizmoSessionEnding_'}:
        regions.append([section,audience,[],set()])
    regions[-1][2].append(b)
    regions[-1][3].update(keys)
def project(k,isolate=False):
    head,tail=fragments[k]
    owner=k=='Lifecycle'
    accessor=tail.index('class CompositionRenderControllerImpl {') if owner else None
    if isolate:
        assert owner
        boundary=tail.index('struct MainAccess {')
        if isolate=='Storage':
            head=fragments['Navigation'][0]
            tail=tail[:boundary]+'}\n'
        else:
            tail=tail[:accessor]+tail[boundary:]
            owner=False
    declarations,defs,impl,storage,early='','','','',''
    access={}
    for i,(section,audience,blocks,keys) in enumerate(regions):
        ident=section+str(i)
        t='Crc'+ident
        fn='get'+ident
        member='part'+str(i)
        fields=''.join(blocks)
        access.update({field:fn for field in keys})
        for key in commonNames:
            fields=re.sub(r'\b'+key+r'\b','ControllerRuntime::'+key,fields)
        if k in audience and (isolate!='Host' or keys & (uses[k]|{'hostWidget_','gizmoSessionEnding_'})):
            definition='struct '+t+' {\n'+fields+'};\n'
            if keys&{'hostWidget_','gizmoSessionEnding_'}:early+=definition
            else:defs+=definition
        storage+='  '+t+' '+member+';\n'
        for cv in ('','const '):
            suffix=' const' if cv else ''
            declarations+='  '+cv+'struct '+t+'& '+fn+'()'+suffix+';\n'
            impl+=cv+t+'& ControllerRuntime::'+fn+'()'+suffix+' {return static_cast<'+cv+'ControllerStorage&>(*this).'+member+';}\n'
    # Keep the runtime definition identical across consumers.
    def rewrite(s):
        return re.sub(r'(?<!::)(?<!decltype\(auto\) )\b\w+_\b',lambda m:access[m[0]]+'().'+m[0] if m[0] in access else m[0],s)
    forward=''.join('struct Crc'+v[0]+str(i)+';\n' for i,v in enumerate(regions))
    h=head+forward+early+a[932].replace('class Runtime','class ControllerRuntime')+span(933,936).replace('Impl = Runtime','Impl = ControllerRuntime')
    h+=nested+declarations+rewrite(methods)+'};\n'+defs
    if owner:h+='struct ControllerStorage final : ControllerRuntime {\n'+storage+'};\n'+impl
    s=h+'}\n'+rewrite(tail).replace('  ControllerRuntime runtime_;','  ControllerStorage runtime_;')
    def keep(m):
        inc=m[1]
        if inc in ('opencv2/opencv.hpp','opencv2/imgproc.hpp','DiligentCore/Graphics/GraphicsEngine/interface/RenderDevice.h'):return ''
        if inc=='opencv2/core.hpp' and 'cv::' not in s:return ''
        if inc=='DeviceContext.h' and k not in ('Gpu','Frame','Lifecycle'):return ''
        if inc=='wobjectimpl.h' and (k!='Lifecycle' or isolate=='Storage'):return ''
        if inc=='Render/SceneShadowProjection.hpp' and k!='Frame':return ''
        if inc.startswith('Q') and inc not in ('QtGlobal','QWidget','QApplication','QCoreApplication','QVariant','QDebug','QLoggingCategory','QMetaObject','QFuture','QHash','QString','QList','QVector','QTransform','QRect','QPointF','QImage','QTimer','QSettings','QSize','QColor','QFont','QDir','QFileInfo') and inc not in re.sub(r'^#include.*','',s,flags=re.M):return ''
        return m[0]
    return re.sub(r'^#include <(.*)>$',keep,s,flags=re.M)
if sys.argv[1]=='ports':
    for k in sys.argv[2:] or ['Frame','Overlay','Input','Lifecycle','Navigation','Gpu','Editing','Paths']:
        run('ports',k,project(k),['Impl',*clients])
if sys.argv[1] in ('kernels','testmath'):
    if sys.argv[1]=='kernels':
        compileD()
        compileD(True)
    code="""#include <algorithm>
#include <cmath>
#include <cstdio>
extern "C" {
"""+'\n'.join(abi.values())+"""
}
double worst=0;
bool match(float x,float y){
    double d=std::abs(double(x)-double(y));
    worst=std::max(d,worst);
    return d<=1.e-5*(1+std::abs(double(y)));
}
int main(){
    for(int i=0;i<1024;++i){
        float out[66];
        float yaw=(i-512)*1.41f, pitch=(i-512)*.35f;
        float r=3.14159265358979323846f/180.f;
        crcForward(yaw,pitch,out);
        float c=std::cos(std::clamp(pitch,-89.f,89.f)*r);
        if(!match(out[0],std::sin(yaw*r)*c)||!match(out[1],std::sin(std::clamp(pitch,-89.f,89.f)*r))||!match(out[2],-std::cos(yaw*r)*c))return 1;
        float w=(i%64)*193.f,h=(i%37)*241.f;
        int down=i%5;
        float area=std::max(1.f,w)*std::max(1.f,h);
        if(!match(crcCacheScale(w,h,down),std::min(1.f/std::max(1,down),std::sqrt(16.f*1024*1024/area))))return 2;
        double x=(i-512)*0.123,y=(i%19-9)*0.763;
        if(i==0)x=y=0;
        float radius=i%14+1.f, angle=i*.075f;
        crcDrag(x,y,angle,radius,out);
        float a=std::atan2(float(y),float(x))-angle;
        if(!match(out[0],std::clamp(float(std::hypot(x,y))/radius,.05f,20.f))||!match(out[1],std::cos(a))||!match(out[2],std::sin(a)))return 3;
        float roundness=(i%101)/100.f;
        crcOutline(w,h,radius,roundness,angle,out);
        for(int j=0;j<=32;j++){
            float th=6.283185307179586f*j/32.f;
            float u=std::cos(th)*radius, v=std::sin(th)*radius*roundness;
            if(!match(out[2*j],w+u*std::cos(angle)-v*std::sin(angle))||!match(out[2*j+1],h+u*std::sin(angle)+v*std::cos(angle)))return 4;
        }
    }
    std::printf("4096 tests, max absolute error %.9g",worst);
}
"""
    f=bench/'Check.cpp'
    f.write_text(code,newline='\n')
    exe=f.with_suffix('.exe')
    sp.run(['clang-cl','/nologo','/EHsc','/MDd','/Od','/std:c++20','/c',f,'/Fo'+str(f.with_suffix('.obj'))],check=True)
    sp.run(['link.exe','/nologo','/out:'+str(exe),f.with_suffix('.obj'),bench/'Math.obj'],check=True)
    sp.run([exe],check=True)

if sys.argv[1]=='deltas':
    for k in [*changes,'Navigation']:
        s=project(k)
        if k=='Navigation':
            expr='std::clamp(scale, 0.25f, 1.0f)'
            assert s.count(expr)==1
            delta=s.replace(expr,expr.replace('0.25f','0.26f'))
        else:delta=changed(k,s)
        run('ports','Edit'+k,delta,['Impl',*clients])
    f=dest/'light/ChangedDraw.cpp'
    target=bench/'EditDraw.obj'
    t=time.perf_counter()
    sp.run(['clang-cl','/nologo','/w','@'+str(f.with_suffix('.rsp')),'/c',f,'/Fo'+str(target)],check=True)
    row=['EditDraw',0,round(time.perf_counter()-t,3),0,target.stat().st_size]
    print(row,flush=True)
    target.with_suffix('.json').write_text(json.dumps(row))
if sys.argv[1]=='reportports':
    def measure(d,name,source=None):
        rec=json.loads((d/(name+'.json')).read_text())
        assert rec[1]==0,rec
        if source is not None:
            assert (d/(name+'.cpp')).read_text(encoding='utf8')==source
        return rec[2]
    def symbols(objs):
        lines=sp.check_output(['llvm-nm',*objs],text=True,errors='replace')
        api=set(re.findall(r' T (\?(?:\w+@|\?[01])CompositionRenderController@Artifact@@\S+)',lines))
        defs=set(re.findall(' [TDRBSW] (\\S+)',lines))
        refs=set(re.findall(' U (\\S+)',lines))
        return api,refs-defs,defs,refs
    old=study/'roles'
    total=measure(bench,'Math')
    totalobj=(bench/'Math.obj').stat().st_size
    keys=set.union(*(v[3] for v in regions))
    for k in roles:
        s=project(k)
        t=measure(bench,k,s)
        total+=t
        totalobj+=(bench/(k+'.obj')).stat().st_size
        print(k,t,'state fields',sum(len(x[3]) for x in regions if k in x[1]),'of',len(keys),'includes',s.count('#include'), 'Qt',s.count('#include <Q'))
    print('old includes',generate('Input').count('#include'),generate('Input').count('#include <Q'))
    print('private',total,'total',total+1198.893,'obj',totalobj)
    print('pcm bytes',sum((d/(mod+suffix+'.pcm')).stat().st_size for d,suffix in [(base,''),(out/'split','-Operations'),(work/'new','-Drawing'),(dest/'light','-Impl')]))
    assert not list(bench.glob('*.pcm'))
    oldapi,oldext,_,_=symbols([old/(n+'.obj') for n in roles if n!='Overlay'])
    api,ext,defs,refs=symbols([bench/(n+'.obj') for n in [*roles,'Math']])
    print('API',len(oldapi),len(api),'new refs',len(ext-oldext),[x[:88] for x in sorted(ext-oldext)[:15]])
    assert api==oldapi
    assert ext-oldext <= {'_hypot','sinf','cosf','atan2f','sqrtf'}
    if (bench/'EditHost.json').exists():
        owners=['Storage','Host']
        isolated=[n for n in roles if n!='Lifecycle']+owners+['Math']
        altapi,altext,altdefs,altrefs=symbols([bench/(n+'.obj') for n in isolated])
        assert altapi==api and altext==ext, (len(altapi),list(altext-ext)[:3])
        alt=total-measure(bench,'Lifecycle')
        for k in owners:
            t=measure(bench,k,project('Lifecycle',k))
            print(k,t)
            alt+=t
        print('9 roles',alt,alt+1198.893,measure(bench,'EditHost',changed('Lifecycle',project('Lifecycle','Host'))),sum((bench/(k+'.obj')).stat().st_size for k in isolated))
    for n in ['crcForward','crcDrag','crcOutline','crcCacheScale']:assert n in refs&defs,n
    for n in changes:
        oldname='Frame' if n=='Overlay' else n
        print(n,measure(bench,'Old'+n,changed(n,(old/(oldname+'.cpp')).read_text(encoding='utf8'))),measure(bench,'Edit'+n,changed(n,project(n))))
    print('navigation',measure(bench,'EditNavigation'),'history',measure(bench,'EditDraw'),'d',measure(bench,'ChangeD'))
if sys.argv[1]=='oldmath':
    s=(study/'roles/Frame.cpp').read_text(encoding='utf8')
    oldcap='compositionCacheMaxPixels = 16 * 1024 * 1024'
    assert s.count(oldcap)==1
    run('ports','OldMath',s.replace(oldcap,oldcap.replace('16','17')),['Impl',*clients])
if sys.argv[1]=='isolate':
    for k in ['Storage','Host','EditHost']:
        s=project('Lifecycle','Storage' if k=='Storage' else 'Host')
        if k=='EditHost':s=changed('Lifecycle',s)
        run('ports',k,s,['Impl',*clients])
