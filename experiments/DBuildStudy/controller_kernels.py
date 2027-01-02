from ports import *
trial=study/'kernels'
trial.mkdir(exist_ok=True)
units4=['Input','Overlay','Frame','Gpu']
sources={n:(bench/(n+'.cpp')).read_text(encoding='utf8') for n in units4}
for n,s in sources.items():assert project(n)==s
def swap(s,x,y):
    assert s.count(x)==1,(x,s.count(x))
    return s.replace(x,y)
def compileCpp(n,s):run('kernels',n,s,['Impl',*clients])
if sys.argv[1]=='oldpad':
    compileCpp('OldPad',swap(sources['Gpu'],'kRasterCoveragePad = 1.0f','kRasterCoveragePad = 2.0f'))
interfaces={
'Input':"""int crcHandle(float,float,double,double);
int crcNearest(float,float,double,double,float*);
void crcSnap(double,double,double,double,double*);
void crcTransform(double,double,double,double,double,double,int,const float*,double*);""",
'Overlay':"""int crcStride(int);
float crcNice(float);
int crcGrid(float,float,float,float,float,int,float*);
void crcGuides(double,double,double,double,float*);
void crcRadial(float,float,float,float*);
void crcEdge(float,float,float,float,float,float,float,float,float*);"""}
def variant(n):
    s=sources[n]
    def replace(lo,hi,v,start=0):
        nonlocal s
        i=s.index(lo,start)
        j=s.index(hi,i)
        s=s[:i]+v+'\n'+s[j:]
    if n=='Input':
        replace('  constexpr float kHandleHitSize','  if (containsHandle','''  const auto containsHandle = [&](float x, float y) {
    const auto p = renderer->canvasToViewport({x,y});
    return crcHandle(p.x,p.y,viewportPos.x(),viewportPos.y()) != 0;
  };''')
        replace('      const QPointF delta = QPointF(x, y) - canvasPos;', '        outFrame = point.frame;', '''      if (crcNearest(x,y,canvasPos.x(),canvasPos.y(),&bestDistanceSq)) {''')
        replace('            const QPointF delta = localPos - dragStartVertexLocal;', '          }\n          vertex.position = constrainedLocalPos;', '''            double point[2];
            crcSnap(localPos.x(),localPos.y(),dragStartVertexLocal.x(),dragStartVertexLocal.y(),point);
            constrainedLocalPos = QPointF(point[0],point[1]);''')
        replace('constexpr double kPi = 3.14159265358979323846; const double length = std::hypot(d.x()', ' } const int w =', 'double xy[2]; crcSnap(d.x(),d.y(),0,0,xy); d=QPointF(xy[0],xy[1]);')
        replace('      if (getEditing202().draggingMotionPathGroupTransform_', '      t3d.setPositionKeyFrameValueAt(keyTime', '''      const auto mode=getEditing202().draggingMotionPathGroupTransform_;
      double xy[2];
      crcTransform(point.x(),point.y(),groupPivot.x(),groupPivot.y(),delta.x(),delta.y(),
                   mode==MotionPathGroupTransform::Translate?0:mode==MotionPathGroupTransform::Scale?1:2,drag,xy);
      point=QPointF(xy[0],xy[1]);''',s.index('    crcDrag('))
    if n=='Overlay':
        replace('  constexpr int maxLabelsPerAxis', '  const auto drawNumberAtWorldPoint', '  const int labelStride=crcStride(majorCount);')
        replace('    const auto niceGridInterval =', '    const bool percentGrid', '    const auto niceGridInterval = crcNice;')
        replace('        const float left = static_cast<float>(bounds.left());', '        getDisplayAndScheduling227().guideVerticals_.push_back(left);', '''        float guides[6];
        crcGuides(bounds.x(),bounds.y(),bounds.width(),bounds.height(),guides);
        const auto [left,centerX,right,top,centerY,bottom]=guides;''',s.index('const auto guideLayer'))
        replace('    const Detail::float2 start{\n        position.x()', '    renderer->drawThickLineLocal(start', '''    float endpoints[4];
    crcEdge(position.x(),position.y(),cosine,sine,local.x(),local.y(),next.x(),next.y(),endpoints);
    const Detail::float2 start{endpoints[0],endpoints[1]},end{endpoints[2],endpoints[3]};''')
        replace('      const int radialCount = 24;', '            getViewport107().gridSettings_.minorStyle.thickness,', '''      float radial[48];
      crcRadial(centerX,centerY,maxRadius,radial);
      for(int i=0;i<24;++i) {
        getDeviceTools0().renderer_->drawThickLineLocal(
            {centerX,centerY},{radial[i*2],radial[i*2+1]},''')
        replace('          constexpr int kMaximumLinesPerAxis', '        };\n\n    if (!getViewport111()', '''          float coords[64];
          for(int axis=0;axis<2;++axis) {
            for(int start=0;start<4096;start+=64) {
              const int count=crcGrid(axis?gridOriginY:gridOriginX,axis?gridExtentH:gridExtentW,
                  axis?spacingY:spacingX,zoom,minimumViewportSpacing,start,coords);
              for(int j=0;j<count;++j) {
                const float p=coords[j];
                if(axis) getDeviceTools0().renderer_->drawThickLineLocal(
                    {gridOriginX,p},{gridOriginX+gridExtentW,p},thickness,color);
                else getDeviceTools0().renderer_->drawThickLineLocal(
                    {p,gridOriginY},{p,gridOriginY+gridExtentH},thickness,color);
              }
              if(count<64) break;
            }
          }''')
    if n in ('Frame','Gpu'):s=frameVariant(n,s)
    return s.replace('namespace Artifact {','extern "C" {\n'+interfaces[n]+'\n}\nnamespace Artifact {',1)
if sys.argv[1]=='io':
    for n in ['Input','Overlay']:compileCpp(n,variant(n))
interfaces['Frame']="""void crcProjection(float,float*);
int crcEligible(int,int,int,int,int,int,int);
void crcSize(float,float,float,int*);
int crcCacheMode(int,int);
int crcKey(int,int,int);"""
interfaces['Gpu']="""int crcPasses(int,int*);
int crcBounds(const float*,float*);
int crcDamage(const float*,unsigned,unsigned,unsigned*);"""
def frameVariant(n,s):
    if n=='Frame':
        i=s.index('    constexpr float fallbackFovDegrees')
        j=s.index('    const QVector3D fallbackTarget',i)
        s=s[:i]+'''    float projection[2];
    crcProjection(fallbackHeight,projection);
    const float fallbackFovDegrees=projection[0], fallbackDistance=projection[1];
'''+s[j:]
        i=s.index('    const bool compositionSpaceCacheEligible =')
        j=s.index('        std::all_of(layers.cbegin()',i)
        s=s[:i]+'''    const bool compositionSpaceCacheEligible =
        crcEligible(getDisplayAndScheduling225().compositionSpaceGpuCachePresentationReady_,
          pipelineEnabled,frameOutOfRange,has3DCamera,getViewport133().showIsolationOverlay_,
          getViewport128().showXRayOverlay_,getViewport128().showGhostedContext_) &&
        isFrontOrthographicViewport() &&
'''+s[j:]
        i=s.index('      compositionCacheSize = QSize(')
        j=s.index('      compositionCacheKey =',i)
        s=s[:i]+'''      int cacheSize[2];
      crcSize(cw,ch,compositionCacheScale,cacheSize);
      compositionCacheSize=QSize(cacheSize[0],cacheSize[1]);
'''+s[j:]
        i=s.index('      compositionSpaceCacheHit =\n')
        j=s.index('    }',i)
        s=s[:i]+'''      const int mode=crcCacheMode(compositionSpaceCacheActive,
          compositionSpaceCacheActive && getDisplayAndScheduling224().compositionSpaceGpuCache_.contentKey==compositionCacheKey);
      compositionSpaceCacheHit=mode==1;
      compositionSpaceCacheBuild=mode==2;
'''+s[j:]
        i=s.index('    const int framePassPlanKey =')
        j=s.index('    const bool framePassPlanChanged',i)
        return s[:i]+'''    const int framePassPlanKey=crcKey(useRamPreviewFallback,pipelineEnabled,static_cast<bool>(comp));
'''+s[j:]
    i=s.index('  plan.reserve(8);',s.index('ControllerRuntime::buildFrameRenderPassPlan'))
    j=s.index('  return plan;',i)
    entries=re.findall(r'plan\.push_back\(.*?\}\);',s[i:j],re.S)
    assert len(entries)==10,len(entries)
    s=s[:i]+'''  int passIds[9];
  const int count=crcPasses(pipelineEnabled,passIds);
  plan.reserve(count);
  for(int i=0;i<count;++i) {
    switch(passIds[i]) {
'''+''.join('    case '+str(k)+': '+v+' break;\n' for k,v in enumerate(entries))+'''    }
  }
'''+s[j:]
    for label,corners,call,ending in [
        ('mapDamageRectToRenderTarget','canvasCorners','canvasToViewport','''  unsigned output[4];
  if(!crcDamage(points,targetWidth,targetHeight,output))return {};
  region={output[0],output[1],output[2],output[3]};
  if(!region.validFor(targetWidth,targetHeight))return {};
  return region;'''),
        ('mapRenderTargetRegionToCanvas','targetCorners','viewportToCanvas','''  float box[4];
  if(!crcBounds(points,box))return {};
  return QRectF(QPointF(box[0],box[1]),QPointF(box[2],box[3])).normalized();''')]:
        i=s.index('  float minX =',s.index('ControllerRuntime::'+label))
        j=s.index('\n}',i)
        s=s[:i]+'''  float points[8];
  int cursor=0;
  for(const QPointF& corner : '''+corners+''') {
    const auto mapped=getDeviceTools0().renderer_->'''+call+'''(
        {static_cast<float>(corner.x()),static_cast<float>(corner.y())});
    points[cursor++]=mapped.x;
    points[cursor++]=mapped.y;
  }
'''+ending+s[j:]
    return s
if sys.argv[1]=='fg':
    for n in ['Frame','Gpu']:compileCpp(n,variant(n))
dEdits={'Input':('size=16.0f','size=17.0f'),'Overlay':('labels=24','labels=25'),'Frame':('fov=45.0f','fov=46.0f'),'Pad':('pad=1.0','pad=2.0')}
def dc(n,edited):
    source='Frame' if n=='Pad' else n
    s=(lab/('controller_'+source.lower()+'.d')).read_text()
    if edited:s=swap(s,*dEdits[n])
    key=('EditD' if edited else 'D')+n
    f=trial/(key+'.d')
    f.write_text(s,newline='\n')
    obj=f.with_suffix('.obj')
    t=time.perf_counter()
    sp.run([ldc,'-betterC','-c','-g','-O0',f,'-of='+str(obj)],check=True)
    row=[key,0,round(time.perf_counter()-t,3),0,obj.stat().st_size]
    print(row,flush=True)
    f.with_suffix('.json').write_text(json.dumps(row))
if sys.argv[1]=='dcompile':
    for n in units4[:3]:dc(n,False)
    for n in dEdits:dc(n,True)
controls={'Input':('threshold = 14.0f / std::max','threshold = 15.0f / std::max'),
 'Overlay':('constexpr float thickness = 2.5f;', 'constexpr float thickness = 2.6f;'),
 'Frame':('orientationFovDegrees = 45.0f','orientationFovDegrees = 46.0f')}
if sys.argv[1]=='control':
    for n,(x,y) in controls.items():
        for tag,s in [('Before',sources[n]),('After',variant(n))]:
            compileCpp(tag+n,swap(s,x,y))
interfaces['Paths']='''int crcDotStep(int,int);
int crcPathStep(int*,float*,int*,int*,float,int,int,int*,float*);'''
sources['Paths']=(bench/'Paths.cpp').read_text(encoding='utf8')
assert project('Paths')==sources['Paths']
pathLoop="""        int frames[16]={start.frame,end.frame};
        float coords[32]={start.x,start.y,end.x,end.y};
        int depths[8]={0},top=1,frame=0,ready=0;
        float xy[2]={};
        auto& path=getEditing170().motionPathCache_.pathPoints;
        while(top) {
          const int op=crcPathStep(frames,coords,depths,&top,curvatureTolerance,
              path.size()>=kMaxCurveSamples,ready,&frame,xy);
          ready=0;
          if(op==1) {
            const auto midpoint=evaluatePoint(frame);
            xy[0]=midpoint.x; xy[1]=midpoint.y; ready=1;
          } else if(op==2 || op==3) {
            MotionPathCacheEntry::Pt pt{frame,xy[0],xy[1]};
            if(op==2) path.push_back(pt);
            else path.back()=pt;
          }
        }
"""
def pathSource():
    s=sources['Paths']
    i=s.index('      const auto appendAdaptiveSegment =')
    j=s.index('      auto previous = evaluatePoint',i)
    s=s[:i]+'''      const auto appendAdaptiveSegment = [&](const auto& start,const auto& end) {
'''+pathLoop+'      };\n'+s[j:]
    s=swap(s,'appendAdaptiveSegment(appendAdaptiveSegment, previous, next, 0);','appendAdaptiveSegment(previous,next);')
    i=s.index('      constexpr int kTargetVelocityDots')
    j=s.index('      for (int frame = minFrame;',i)
    s=s[:i]+'      const int timeDotStep=crcDotStep(minFrame,maxFrame);\n'+s[j:]
    return s.replace('namespace Artifact {','extern "C" {\n'+interfaces['Paths']+'\n}\nnamespace Artifact {',1)
if sys.argv[1]=='path':
    dc('Path',False)
    compileCpp('Paths',pathSource())
dEdits['Path']=('(span+71)/72','(span+72)/73')
if sys.argv[1]=='pathrun':
    dc('Path',False)
    dc('Path',True)
    compileCpp('Paths',pathSource())
    compileCpp('OldDots',swap(sources['Paths'],'kTargetVelocityDots = 72;','kTargetVelocityDots = 73;'))
if sys.argv[1]=='parity':
    t=trial/'Probe.cpp'
    t.write_text('extern "C" {\n'+'\n'.join(interfaces.values())+'\n}\n'+(lab/'controller_kernel_test.inc').read_text(),newline='\n')
    exe=t.with_suffix('.exe')
    sp.run(['clang-cl','/nologo','/std:c++20','/EHsc','/MDd','/Od','/c',t,'/Fo'+str(t.with_suffix('.obj'))],check=True)
    sp.run(['link.exe','/nologo','/out:'+str(exe),t.with_suffix('.obj'),*[trial/('D'+n+'.obj') for n in [*units4[:3],'Path']]],check=True)
    sp.run([exe],check=True)
if sys.argv[1]=='summary':
    def elapsed(d,n,s=None):
        f=d/(n+'.json')
        row=json.loads(f.read_text())
        assert not row[1] and row[4]==f.with_suffix('.obj').stat().st_size,row
        if s is not None:assert f.with_suffix('.cpp').read_text(encoding='utf8')==s,n
        return row[2]
    same=['Navigation','Editing','Host','Storage','Math']
    cpp=units4+['Paths']
    ds=['DInput','DOverlay','DFrame','DPath']
    old=[bench/(k+'.obj') for k in same+cpp]
    new=[bench/(k+'.obj') for k in same]+[trial/(k+'.obj') for k in cpp+ds]
    common=1198.893+sum(elapsed(bench,n) for n in same)
    before=common+sum(elapsed(bench,n) for n in cpp)
    after=common+sum(elapsed(trial,n,pathSource() if n=='Paths' else variant(n)) for n in cpp)+sum(elapsed(trial,n) for n in ds)
    print('common, before, after',common,before,after)
    print('obj',sum(x.stat().st_size for x in old),sum(x.stat().st_size for x in new))
    assert not list(trial.glob('*.pcm'))
    print('pcm',sum((d/(mod+suffix+'.pcm')).stat().st_size for d,suffix in [(base,''),(out/'split','-Operations'),(work/'new','-Drawing'),(dest/'light','-Impl')]))
    def sym(objs):
        txt=sp.check_output(['llvm-nm',*objs],text=True,errors='replace')
        defs=set(re.findall(r' [TRBDSW] (\S+)',txt))
        api=set(re.findall(r' T (\?(?:\w+@|\?[01])CompositionRenderController@Artifact@@\S+)',txt))
        refs=set(re.findall(r' U (\S+)',txt))
        return api,refs-defs,refs&defs
    a0,e0,_=sym(old)
    a1,e1,match=sym(new)
    print('methods',len(a0),len(a1),'additional externals',sorted(e1-e0)[:24])
    assert a0==a1
    functions=set(re.findall(r'crc\w+', ''.join(interfaces.values())))
    print('kernel symbols',len(functions),'missing',functions-match)
    assert not functions-match
    for n in dEdits:
        oldTime=elapsed(trial,'OldPad' if n=='Pad' else 'OldDots') if n in ('Pad','Path') else elapsed(bench,'Edit'+n)
        print(n,oldTime,elapsed(trial,'EditD'+n))
    for n,(x,y) in controls.items():
        print(n,'cpp',elapsed(trial,'Before'+n,swap(sources[n],x,y)),elapsed(trial,'After'+n,swap(variant(n),x,y)))
