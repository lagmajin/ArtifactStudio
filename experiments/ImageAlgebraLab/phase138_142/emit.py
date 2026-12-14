"""Ordered, pure expression trees in one immutable dispatch environment."""
from pathlib import Path

def outputs():
    def screen(tinted):
        base = ('pixel',)
        light = ('rays', '.37', '.28')
        if tinted:
            light = ('mul', light, ('warm',))
        return ('add', base, ('mul', ('inv', base), light))
    return screen(False), screen(True)

def emit(roots):
    lines, names = [], {}
    def visit(tree):
        if tree in names:
            return names[tree]
        op, *args = tree
        if op=='rays':
            expr = f'rays(p,float2({args[0]},{args[1]}))'
        elif op=='pixel':
            expr = 'src[p].rgb'
        elif op=='warm':
            expr = 'float3(1,.6,.25)'
        elif op=='inv':
            expr = f'1-{visit(args[0])}'
        elif op in ('add','mul'):
            sign = '+' if op=='add' else '*'
            expr = visit(args[0])+sign+visit(args[1])
        else:
            raise ValueError(op)
        name = f'v{len(names)}'
        names[tree] = name
        lines.append(f'    precise float3 {name}={expr};')
        return name
    for target,root in zip(('dst','warm'),roots,strict=True):
        name = visit(root)
        lines.append(f'    {target}[p]=float4({name},1);')
    return '\n'.join(lines)

if __name__=='__main__':
    body = emit(outputs())
    assert body.count('rays(')==1 and body.count('src[p]')==1
    a,b = ('rays','.37','.28'),('rays','.38','.28')
    assert emit((a,b)).count('rays(')==2
    assert emit((('mul',a,b),('mul',b,a))).count('*')==2
    template = Path(__file__).with_name('Kernel.hlsl').read_text()
    Path('auto.hlsl').write_text(template.replace('// GENERATED',body),newline='\n')
    print(body)
