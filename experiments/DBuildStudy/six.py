from controller_rest import *
import hashlib,os
dest=out/'six'
dest.mkdir(exist_ok=True)
src=remap(read('Impl'))
assert src==(work/'new/Impl.cpp').read_text(encoding='utf8')
view=remap(read('ViewNavigation'))
def edit(a):
    assert a.count('viewUndoStack_.size() > 32')==1
    return a.replace('viewUndoStack_.size() > 32','viewUndoStack_.size() > 33')
def build(group,name,a,kind='impl',extra=''):
    folder=dest/group
    folder.mkdir(exist_ok=True)
    f=folder/(name+'.cpp')
    f.write_text(a,encoding='utf8',newline='\n')
    obj=f.with_suffix('.obj')
    pcm=folder/(mod+'-Impl.pcm')
    orig=work/'new'
    rsp=(orig/('ViewClient.rsp' if kind=='client' else 'Impl.rsp')).read_text()
    rsp=rsp.replace(str(orig/pcm.name),str(pcm))
    if kind=='unit':
        rsp=rsp.replace('-x c++-module -fmodule-output="'+str(pcm)+'"','')
        rsp+='\n-fmodule-file="'+mod+':Impl='+str(pcm)+'"'
    if kind=='impl':
        assert '-fmodule-output="'+str(pcm)+'"' in rsp
    f.with_suffix('.rsp').write_text(rsp+'\n'+extra)
    t=time.perf_counter()
    rc=sp.call(['clang-cl','/nologo','/w','@'+str(f.with_suffix('.rsp')),'/c',f,'/Fo'+str(obj)])
    row=[name,rc,round(time.perf_counter()-t,3),pcm.stat().st_size if not rc and kind=='impl' else 0,obj.stat().st_size if not rc else 0]
    print(row,flush=True)
    f.with_suffix('.json').write_text(json.dumps(row))
    if rc:sys.exit(rc)
if sys.argv[1]=='before':
    build('before','ChangedImpl',edit(src))
    build('before','ChangedView',view,'client')
# Positions refer to the consolidated rest/new source verified above.
groups={
    'Draw': ([(989,993),(2676,2691)],[(2706,2721),(2723,2740)]),
    'Gpu': ([(732,753),(2785,2785)],[(3320,3324)]),
    'Layer': ([(1368,1368),(1374,1374),(1515,1522),(1626,1632),(2919,2928)],[(3211,3216),(3218,3225),(3227,3239)]),
    'MaskGizmo': ([(1372,1372),(1376,1388),(2993,3015),(3041,3047)],[(3051,3060)]),
    'Cache': ([(1728,1746),(1976,1976),(2392,2402)],[(1978,1978),(3312,3312)]),
    'Frame': ([(922,942),(2813,2817),(2865,2895)],[(2858,2863),(2897,2907)])
}
def split():
    lines=src.splitlines(True)
    def take(i,j):
        a=''.join(lines[i-1:j])
        assert a.strip() and not any(x=='' for x in lines[i-1:j])
        lines[i-1:j]=['']*(j-i+1)
        return a
    units={}
    bases=[]
    structs=''
    head=src[:src.index('namespace Artifact {')].replace('export module '+mod+':Impl;', 'module '+mod+';\nimport :Impl;').replace('import '+mod+';','')
    head+='namespace Artifact {\nusing namespace CompositionRenderControllerDetail;\n'
    for name,(fields,methods) in groups.items():
        base='Controller'+name+'State'
        bases.append('public '+base)
        structs+='struct '+base+' {\n'+''.join(take(*r) for r in fields)+'};\n'
        unit=head
        for i,j in methods:
            sig,body=take(i,j).split('{',1)
            assert body.rstrip().endswith('}')
            lines[i-1]=sig.rstrip()+';\n'
            unit+=re.sub(r'\b(\w+)\(',r'CompositionRenderControllerImpl::\1(',sig,count=1)+'{'+body
        units[name]=unit+'}\n'
    assert lines[702].strip()=='export class CompositionRenderControllerImpl {'
    lines[702]=structs+lines[702].replace(' {',' : '+', '.join(bases)+' {')
    return ''.join(lines),units
if sys.argv[1] in ('after','resume','generate'):
    impl,units=split()
    jobs=[('Impl',impl,'impl'),('ViewClient',view,'client')]+[(n,a,'unit') for n,a in units.items()]+[('ChangedDraw',edit(units['Draw']),'unit')]
    for n,a,k in jobs:
        p=dest/'after'/(n+'.json')
        if sys.argv[1]=='generate':
            print(n,len(a))
            continue
        if sys.argv[1]=='resume' and p.exists() and not json.loads(p.read_text())[1] and p.with_suffix('.cpp').read_text(encoding='utf8')==a:continue
        build('after',n,a,k)
if sys.argv[1]=='test':
    impl,units=split()
    for name,(_,ranges) in groups.items():
        for lo,hi in ranges:
            old=''.join(src.splitlines(True)[lo-1:hi])
            assert old in units[name].replace('CompositionRenderControllerImpl::','',1) or old in units[name].replace('CompositionRenderControllerImpl::','')
    print('11 method bodies preserved')
    for tag,code in [('inline',src),('split',units['Draw'])]:
        for cap,s in [(32,code),(33,edit(code))]:
            method=re.search(r'  void (?:CompositionRenderControllerImpl::)?pushViewHistory\(\) \{.*?\n  \}',s,re.S)[0]
            test="""#include <vector>
struct CompositionRenderController {enum class ViewportNavigationMode {Off,On};};
struct CompositionRenderControllerImpl {
    using Mode=CompositionRenderController::ViewportNavigationMode;
    Mode viewportNavigationMode_=Mode::Off;
    bool renderer_=true, restoringViewState_=false;
    std::vector<int> viewUndoStack_,viewRedoStack_;
    int sample=0;
    int captureViewState(){return sample++;}
"""
            test+=method+'\n};' if tag=='inline' else 'void pushViewHistory();\n};\n'+method
            test+="""
int main(){
    CompositionRenderControllerImpl a;
    a.viewRedoStack_.push_back(7);
    for(int i=0;i<3;i++){
        a.renderer_=i!=0;
        a.restoringViewState_=i==1;
        a.viewportNavigationMode_=i==2?a.Mode::On:a.Mode::Off;
        a.pushViewHistory();
        if(a.sample||!a.viewUndoStack_.empty()||a.viewRedoStack_.size()!=1)return 1;
    }
    a.viewportNavigationMode_=a.Mode::Off;
    for(int i=0;i<50;i++){
        a.pushViewHistory();
        int n=i+1<CAP?i+1:CAP;
        if(a.viewUndoStack_.size()!=n||!a.viewRedoStack_.empty())return 2;
        for(int j=0;j<n;j++)if(a.viewUndoStack_[j]!=i+1-n+j)return 3;
    }
}
""".replace('a.Mode::','CompositionRenderControllerImpl::Mode::').replace('CAP',str(cap))
            f=dest/(tag+str(cap)+'.cpp')
            f.write_text(test,encoding='utf8',newline='\n')
            exe=f.with_suffix('.exe')
            sp.run(['clang-cl','/nologo','/EHsc','/w',f,'/Fo'+str(f.with_suffix('.obj')),'/Fe'+str(exe)],check=True)
            sp.run([exe],check=True)
            print(tag,cap,'OK')
