from full import *
roles={
 'Navigation':['ViewNavigation','ViewportSettings'],
 'Lifecycle':['','CompositionBinding','Diagnostics'],
 'Gpu':['GpuPasses','GpuPresentation','GpuResources'],
 'Frame':['FrameExecution','Overlays'],
 'Input':['Interaction','MouseMove','MousePress','MouseRelease'],
 'Paths':['PathEditing','MotionPath','PaintEditing','RigEditing'],
 'Editing':['LayerEditing','TextEditing','Tracking']
}
assert sorted(sum(roles.values(),[]))==sorted(clients)
unified,chunks=migrate(True)
assert unified==(study/'new/Unified.cpp').read_text(encoding='utf8')
a=['']+unified[: -len(''.join(chunks))].splitlines(True)
chunks=dict(zip(clients,chunks))
def span(i,j):return ''.join(a[i:j+1])
# Group adjacent fields so that bases are constructed in original declaration order.
bounds={1053:'DeviceTools',1169:'Pipeline',1334:'Presentation',1818:'Gesture',2100:'Viewport',
        2399:'PreviewCache',2642:'Editing',3223:'DisplayAndScheduling'}
states={n:'' for n in bounds.values()}
methods=''
p=[i for i in range(937,3224) if re.match('^  [a-zA-Z_]',a[i])]+[3224]
for i,j in zip(p,p[1:]):
    block=span(i,j-1)
    lead=block.split(';')[0]
    if i!=1556 and (re.search(r'\w+_\b',lead) or i in (1020,1054,1056,1114,1232,1246,2232,2400,2444,2556,2707)):
        states[next(n for end,n in bounds.items() if i<=end)]+=block
    else:methods+=block
def linkage(src):
    src=src.replace('ControllerRuntime::HostFrameSnapshot\nControllerRuntime::capture','ControllerRuntime::HostFrameSnapshot ControllerRuntime::capture')
    return re.sub(r'^([A-Za-z][\w:<>, *&]*?ControllerRuntime::\w+\()',r'extern "C++" \1',src,flags=re.M)
def generate(role):
    owner=role=='Lifecycle'
    h=span(1,737)
    if not owner:
        h=h.replace(a[421],'extern '+a[421])
        for i,j in [(557,565),(569,575),(577,584),(588,596)]:
            h=h.replace(span(i,j),span(i,j).split('{',1)[0].rstrip()+';\n')
    for i in (423,543,547,551,625,688,732):
        h=h.replace(a[i],'extern "C++" '+a[i])
    h=h.replace('constexpr size_t lineDebugKindCount()', 'extern "C++" inline constexpr size_t lineDebugKindCount()')
    h+='extern "C++" {\n'+span(738,929)
    for n,s in states.items():h+='struct Private'+n+'State {\n'+s+'};\n'
    h+=a[932].replace('class Runtime','class ControllerRuntime').replace(' {',', '+', '.join('public Private'+n+'State' for n in states)+' {')
    h+=span(933,936).replace('Impl = Runtime','Impl = ControllerRuntime')+methods+'};\n}\n'
    h+='''ControllerRuntime& operations(CompositionRenderControllerImpl*);
CompositionRenderControllerImpl* makeControllerStorage();
void releaseControllerStorage(CompositionRenderControllerImpl*);
'''
    if owner:
        h+='class CompositionRenderControllerImpl {\n'+span(3225,3227).replace('Runtime','ControllerRuntime')+'''public:
  static CompositionRenderControllerImpl* storage(CompositionRenderController* owner){return owner->impl_;}
};
CompositionRenderControllerImpl* playbackStorage(CompositionRenderController* owner){
  return CompositionRenderControllerImpl::storage(owner);
}
'''+span(3230,3232)
    for n in roles[role]:
        m=re.search('struct '+(n or 'Main')+r'Access \{.*?\n\};',span(3233,4500),re.S)
        if m:h+=m[0]+'\n'
    if role=='Frame':h+='CompositionRenderControllerImpl* playbackStorage(CompositionRenderController*);\n'
    if role in ('Input','Editing'):
        h+='namespace CompositionRenderControllerDetail {\n'
        for i in ([4503,4513,4528,4533] if role=='Input' else [4533]):
            assert a[i].rstrip().endswith('{'),a[i]
            h+=a[i].split('{')[0].rstrip()+';\n'
        h+='}\n'
    if owner:h+=span(4501,4547)+'extern "C++" {\n'+span(4548,4862)+'}\n'+span(4863,4864)
    else:h+='}\n'
    return h.replace('  CompositionSpaceGpuCache compositionSpaceGpuCache_', '  PrivatePipelineState::CompositionSpaceGpuCache compositionSpaceGpuCache_')+''.join(linkage(chunks[n]).replace('weakOwner->impl_', 'playbackStorage(weakOwner.data())') for n in roles[role])
if sys.argv[1]=='roles':
    for role in sys.argv[2:] or roles:
        run('roles',role,generate(role),['Impl',*clients])
if sys.argv[1] in ('roles','delta') and len(sys.argv)==2:
    nav=generate('Navigation')
    expr='std::clamp(scale, 0.25f, 1.0f)'
    assert nav.count(expr)==1
    run('roles','ChangedNavigation',nav.replace(expr,expr.replace('0.25f','0.26f')),['Impl',*clients],retry=False)
    f=dest/'light/ChangedDraw.cpp'
    assert f.read_text(encoding='utf8')==edit(small['Draw'])
    target=study/'roles/ChangedDraw.obj'
    t=time.perf_counter()
    sp.run(['clang-cl','/nologo','/w','@'+str(f.with_suffix('.rsp')),'/c',f,'/Fo'+str(target)],check=True)
    row=['ChangedDraw',0,round(time.perf_counter()-t,3),0,target.stat().st_size]
    print(row,flush=True)
    target.with_suffix('.json').write_text(json.dumps(row))
if sys.argv[1]=='checkroles':
    d=study/'roles'
    def row(folder,key):
        data=json.loads((folder/(key+'.json')).read_text())
        assert not data[1],data
        return data[2]
    def nm(paths):
        text=sp.check_output(['llvm-nm',*paths],text=True,errors='replace')
        defs=set(re.findall(r' [TDRBSW] (\S+)',text))
        refs=set(re.findall(r' U (\S+)',text))
        return set(re.findall(r' T (\S+)',text)),refs-defs
    def public(defs):
        return {i for i in defs if re.match(r'^\?(?:\w+@|\?[01])CompositionRenderController@Artifact@@',i)}
    for k in roles:
        assert generate(k)==(d/(k+'.cpp')).read_text(encoding='utf8')
        print(k,row(d,k))
    prev,ext0=nm([study/'new/Unified.obj'])
    defs,ext=nm([d/(k+'.obj') for k in roles])
    print('API',len(public(prev)),len(public(defs)))
    assert public(prev)==public(defs)
    miss=ext-ext0
    print('extra refs',len(miss),[v[:100] for v in sorted(miss)[:10]])
    assert not miss,sorted(miss)[:5]
    # Account for the unchanged primary module and common partitions as in full.py.
    sharedSeconds=sum(row(dest/'light',k) for k in ['Impl',*groups])
    common=sum(row(study/'common',k) for k in other)+sum(row(out/'split',k) for k in ['Operations',*c.names])+sum(row(work/'new',k) for k in ['Drawing','LayerDrawing'])+227.987
    sizes=[(p/(mod+suffix+'.pcm')).stat().st_size for p,suffix in [(base,''),(out/'split','-Operations'),(work/'new','-Drawing'),(dest/'light','-Impl')]]
    assert not list(d.glob('*.pcm'))
    total=sum(row(d,k) for k in roles)
    print('pcm',sizes,sum(sizes)/1048576,'private',total,'shared',sharedSeconds,'common',common,'all',total+sharedSeconds+common)
    print('edits',row(d,'ChangedNavigation'),row(d,'ChangedDraw'))
    print('obj',sum((d/(k+'.obj')).stat().st_size for k in roles))
