from controller import *
qt=Path('C:/vcpkg/installed/x64-windows/debug')
os.environ['PATH']=str(qt/'bin')+';'+os.environ['PATH']
dest=out/'tests'
dest.mkdir(exist_ok=True)
probe=r"""
#include <cmath>
#include <algorithm>
#include <cstdint>
#include <QPointF>
#include <cstdio>
import Math.Vec;
"""
main=r"""
int main(){
    using ArtifactCore::Coordinates::LayerLocalPoint3;
    if(layerLocalPositionDeltaLengthSquared(LayerLocalPoint3{3,4,0},LayerLocalPoint3{0,0,0})!=25) return 1;
    for(int i=0;i<=256;++i){
        double t=i/256.;
        auto p=cubicBezierPoint({0,0},{0,1},{1,1},{1,0},t);
        if(std::abs(p.x()-t*t*(3-2*t))>1e-12||std::abs(p.y()-3*t*(1-t))>1e-12)return 2;
    }
    if(motionPathAdaptiveSampleStep(0,240,1)!=1 || motionPathAdaptiveSampleStep(0,241,1)!=2 ||
       motionPathAdaptiveSampleStep(1,0,1)!=1 || motionPathAdaptiveSampleStep(0,960,16)!=1)return 3;
    puts("OK");
}
"""
for variant in ['current','split']:
    src=dest/(variant+'.cpp')
    code=probe
    for n,func in [('MaskEditing','cubicBezierPoint'),('GizmoEditing','layerLocalPositionDeltaLengthSquared'),('ViewportGeometry','motionPathAdaptiveSampleStep')]:
        a=original(n) if variant=='current' else generate()[1][n]
        code+=re.search(r'(?ms)^\w+ '+func+r'\(.*?^\}',a)[0]+'\n'
    src.write_text(code+main,encoding='utf8')
    flags,mm=settings('GizmoEditing')
    rsp=src.with_suffix('.rsp')
    rsp.write_text(flags+'\n'+'\n'.join(l for l in mm.splitlines() if l.startswith('-fmodule-file=')))
    obj=src.with_suffix('.obj')
    exe=src.with_suffix('.exe')
    sp.run(['clang-cl','/nologo','/w','@'+str(rsp),'/c',src,'/Fo'+str(obj)],check=True)
    sp.run(['C:/Program Files/Microsoft Visual Studio/18/Community/VC/Tools/Llvm/x64/bin/lld-link.exe','/out:'+str(exe),'/libpath:'+str(qt/'lib'),obj,'ArtifactCore/ArtifactCore.lib','Qt6Cored.lib','Qt6Guid.lib','/subsystem:console'],check=True)
    sp.run([exe],check=True)
