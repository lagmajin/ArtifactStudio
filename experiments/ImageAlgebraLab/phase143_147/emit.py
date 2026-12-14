"""Generate the legal transitions of a two-output schedule."""
from pathlib import Path
import json

here = Path(__file__).resolve().parent
kernel = (here.parent/'phase138_142/Kernel.hlsl').read_text().split('[numthreads')[0]
kernel += """
float3 sampleRay(int2 p){
    return rays(uint2(clamp(p,0,int2(sizeOut)-1)),float2(.37,.28));
}
"""
# Two ordered stencils on the same immutable light field.
effects = [
    ('dst', 'src[p].rgb+(1-src[p].rgb)*(({L}+2*{C}+{R})*.25)'),
    ('warm', 'abs({R}-{L})'),
]

def generate(mask,tile):
    terms = [(name,expr) for i,(name,expr) in enumerate(effects) if mask & (1<<i)]
    support = {key:dx for key,dx in zip('LCR',(-1,0,1))
               if any('{'+key+'}' in expr for _,expr in terms)}
    body = kernel
    if tile:
        assert set(support)==set('LCR')
        body += 'groupshared float3 row[16][18];\n'
    body += """[numthreads(16,16,1)]
void main(uint3 id:SV_DispatchThreadID,uint3 lane:SV_GroupThreadID){
    int2 p=int2(id.xy);
"""
    if tile:
        body += """    uint x=lane.x,y=lane.y;
    row[y][x+1]=sampleRay(p);
    if(x==0)row[y][0]=sampleRay(p-int2(1,0));
    if(x==15)row[y][17]=sampleRay(p+int2(1,0));
    GroupMemoryBarrierWithGroupSync();
"""
    body += '    if(any(id.xy>=sizeOut))return;\n'
    for key,dx in support.items():
        value = f'row[y][x+{dx+1}]' if tile else f'sampleRay(p+int2({dx},0))'
        body += f'    precise float3 {key}={value};\n'
    for name,expr in terms:
        body += f'    precise float3 {name}Value='+expr.format(**{k:k for k in support})+';\n'
        body += f'    {name}[p]=float4({name}Value,1);\n'
    return body+'}\n'

if __name__=='__main__':
    edges=[]
    for i,(mask,tile) in enumerate([(1,False),(2,False),(3,False),(3,True)]):
        Path(f'{i}.hlsl').write_text(generate(mask,tile),newline='\n')
        edges.append(dict(mask=mask,shared=3456 if tile else 0))
    Path('edges.json').write_text(json.dumps(edges))
