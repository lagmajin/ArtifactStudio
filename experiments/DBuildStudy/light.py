"""Run with 'light', 'retry' or 'verify' after six.py after."""
from six import *
impl,units=split()
assert impl==(dest/'after/Impl.cpp').read_text(encoding='utf8')
folder=dest/'light'
draw=impl[impl.index('struct ControllerDrawState'):impl.index('struct ControllerGpuState')]
shared="""module;
#define QT_NO_KEYWORDS
#include <QPointF>
#include <QQuaternion>
#include <vector>
#include <chrono>
export module MOD:Impl;
export namespace Artifact {
""".replace('MOD',mod)+draw+"""
void appendHistory(ControllerDrawState&, const ControllerDrawState::ViewState&);
bool maskLock(bool pending,bool mask,bool ellipse);
bool busyFrame(bool viewport,bool rubber,bool shape,bool ghost,bool zoom,bool drag,bool gizmo);
}
"""
head='module;\n#define NOMINMAX\n#define QT_NO_KEYWORDS\n'
def unit(body,includes='',imports=''):
    return head+includes+'\nmodule '+mod+';\nimport :Impl;\n'+imports+'\nnamespace Artifact {\n'+body+'\n}\n'
private=impl.replace(draw,'').replace('export class CompositionRenderControllerImpl','class CompositionRenderControllerImpl')
private=private.replace('export module '+mod+':Impl;', '#include <QtConcurrent>\nmodule '+mod+';\nimport :Impl;').replace('import '+mod+';','')
cls='CompositionRenderControllerImpl'
# Move remaining top-level method bodies out of the class.
extra=''
for n in ['gizmoOwnerForLayer','assertGizmoSession','beginGizmoSession','gizmoSessionValid','planarGizmoPointer','isFrontOrthographicViewport','usesSpatialViewportOrientation','viewportNavigationForwardVector','viewportNavigationViewMatrixFor','viewportNavigationWalkUpFor','viewportNavigationViewMatrix','beginViewportNavigationState','captureViewState','syncSelectedLayerOverlayState','changeDetector','changeDetector']:
    pattern=r'^  (?:static )?[\w &]+\s+&?'+n+r'\([^;{}]*?\)(?: const)? \{(?: return changeDetector_; \}|.*?^  \})'
    m=re.search(pattern,private,re.M|re.S)
    assert m,n
    sig,body=m[0].split('{',1)
    private=private[:m.start()]+sig.rstrip()+';'+private[m.end():]
    sig=sig.replace('static ','').replace(n+'(',cls+'::'+n+'(')
    if n=='captureViewState':sig=sig.replace('ViewState ',cls+'::ViewState ',1)
    extra+=sig+'{'+body+'\n'
decls="""
quint64 lookupSurface(const QHash<QString,quint64>&,const QString&);
void clearOnion(CompositionOnionSkinHistory&);
QRectF selectionBounds(ArtifactIRenderer*,const QPointF&,const QPointF&);
"""
bodies=''.join(a.split('using namespace CompositionRenderControllerDetail;\n')[-1].rsplit('}',1)[0] for a in units.values())
def replace(start,end,repl):
    global bodies
    i=bodies.index(start)
    j=bodies.index(end,i)+len(end)
    orig=bodies[i:j]
    bodies=bodies[:i]+repl+bodies[j:]
    return orig
history=replace('viewUndoStack_.push_back','viewRedoStack_.clear();','appendHistory(*this, captureViewState());')
history=history.replace('captureViewState()','sample').replace('viewUndoStack_','s.viewUndoStack_').replace('viewRedoStack_','s.viewRedoStack_')
bodies=bodies.replace('surfaceGenerations_.value(layer->id().toString(), 1)','lookupSurface(surfaceGenerations_,layer->id().toString())').replace('onionSkinHistory_.reset();','clearOnion(onionSkinHistory_);').replace('viewportRectToCanvasRect(','selectionBounds(')
replace('return maskEditPending_', 'RectangleToolMode::EllipseMask;', 'return maskLock(maskEditPending_,rectangleToolMode_==RectangleToolMode::Mask,rectangleToolMode_==RectangleToolMode::EllipseMask);')
replace('return viewportInteracting_ ||','gizmoSession_.owner != GizmoOwner::None;', '''return busyFrame(viewportInteracting_,isRubberBandSelecting_,isShapeVertexMarqueeSelecting_,
      dropGhostVisible_,isBoxZooming_,interactiveRenderRegionHandleDrag_!=0,gizmoSession_.owner!=GizmoOwner::None);''')
private+='\nnamespace Artifact {\n'+decls+extra+bodies+'\n}\n'+view[view.index('namespace Artifact {'):]
small={
'Draw':unit('void appendHistory(ControllerDrawState& s,const ControllerDrawState::ViewState& sample){\n    '+history+'\n}', '#include <vector>\n#include <QQuaternion>\n#include <QPointF>'),
'Gpu':unit('quint64 lookupSurface(const QHash<QString,quint64>& m,const QString& id){return m.value(id,1);}', '#include <QHash>\n#include <QString>'),
'Layer':unit('''QRectF viewportRectToCanvasRect(ArtifactIRenderer*,const QPointF&,const QPointF&);
QRectF selectionBounds(ArtifactIRenderer* r,const QPointF& a,const QPointF& b){
    return viewportRectToCanvasRect(r,a,b);
}''','#include <QRectF>','import Artifact.Render.IRenderer;'),
'MaskGizmo':unit('bool maskLock(bool pending,bool mask,bool ellipse){return pending||mask||ellipse;}'),
'Cache':unit('void clearOnion(CompositionOnionSkinHistory& h){h.reset();}','','import Artifact.Widgets.CompositionOnionSkinHistory;'),
'Frame':unit('bool busyFrame(bool viewport,bool rubber,bool shape,bool ghost,bool zoom,bool drag,bool gizmo){return viewport||rubber||shape||ghost||zoom||drag||gizmo;}')
}
jobs=[('Impl',shared,'impl'),('PrivateView',private,'unit')]+[(n,a,'unit') for n,a in small.items()]+[('ChangedDraw',edit(small['Draw']),'unit')]
if sys.argv[1] in ('light','retry'):
    for n,a,k in jobs:
        p=folder/(n+'.json')
        if sys.argv[1]=='retry' and p.exists() and not json.loads(p.read_text())[1] and p.with_suffix('.cpp').read_text(encoding='utf8')==a:continue
        build('light',n,a,k)

if sys.argv[1]=='verify':
    qt=Path('C:/vcpkg/installed/x64-windows/debug')
    os.environ['PATH']=str(qt/'bin')+';'+os.environ['PATH']
    code=head+'#include <QString>\n#include <QHash>\n#include <QPointF>\n#include <QQuaternion>\n#include <vector>\nmodule '+mod+';\nimport :Impl;\n'
    code+="""
namespace Artifact { quint64 lookupSurface(const QHash<QString,quint64>&,const QString&); }
using namespace Artifact;
extern "C" int runProbe(int argc){
    const int cap=argc==1?32:33;
    ControllerDrawState s;
    for(int i=0;i<50;++i){
        ControllerDrawState::ViewState sample;
        sample.zoom=float(i);
        s.viewRedoStack_.push_back(sample);
        appendHistory(s,sample);
        int count=i+1<cap?i+1:cap;
        if(s.viewUndoStack_.size()!=count||!s.viewRedoStack_.empty())return 1;
        for(int j=0;j<count;++j)if(s.viewUndoStack_[j].zoom!=i+1-count+j)return 2;
    }
    for(int i=0;i<128;++i){
        if(busyFrame(i&1,i&2,i&4,i&8,i&16,i&32,i&64)!=(i!=0))return 3;
        if(maskLock(i&1,i&2,i&4)!=((i&7)!=0))return 4;
    }
    QHash<QString,quint64> m;
    QString id=QStringLiteral("sample");
    if(lookupSurface(m,id)!=1)return 5;
    m.insert(id,42);
    if(lookupSurface(m,id)!=42)return 6;
    return 0;
}
"""
    build('light','Probe',code,'unit')
    f=folder/'Entry.cpp'
    code='extern "C" int runProbe(int); int main(int argc,char**){return runProbe(argc);}'
    f.write_text(code,encoding='utf8',newline='\n')
    f.with_suffix('.rsp').write_text(settings('Impl')[0])
    sp.run(['clang-cl','/nologo','/w','@'+str(f.with_suffix('.rsp')),'/c',f,'/Fo'+str(f.with_suffix('.obj'))],check=True)
    for name in ['Draw','ChangedDraw']:
        exe=folder/(name+'Test.exe')
        sp.run(['C:/Program Files/Microsoft Visual Studio/18/Community/VC/Tools/Llvm/x64/bin/lld-link.exe','/out:'+str(exe),'/libpath:'+str(qt/'lib'),*[folder/(n+'.obj') for n in ['Entry','Probe','Impl',name,'MaskGizmo','Frame','Gpu']],'Qt6Cored.lib','Qt6Guid.lib','/subsystem:console'],check=True)
        sp.run([exe]+(['33'] if name!='Draw' else []),check=True)
        print(name,'OK')


if sys.argv[1]=='navigation':
    for variant,a,kind in [('after',view,'client'),('light',private,'unit')]:
        clamp='std::clamp(scale, 0.25f, 1.0f)'
        assert a.count(clamp)==1
        build(variant,'ChangedNavigation',a.replace(clamp,clamp.replace('0.25f','0.26f')),kind)
