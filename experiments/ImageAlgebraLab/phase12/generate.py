from pathlib import Path
import runpy
lab=Path(__file__).resolve().parent
runpy.run_path(str(lab.parent/"phase11/generate.py"))
body=(lab.parent/"phase11/Cache.hlsl").read_text()
body=body[body.index("void filterPatch"):body.index("#define PATCH")]
body=body.replace("filterPatch","packedFilter").replace("uint i,uint mode","uint i").replace("loadPatch(","unpackSource(").replace(",mode);",");")
Path("PackedBody.hlsli").write_text(body,newline="\n")
p=Path("adaptive.cpp")
s=p.read_text()
def edit(a,b):
    global s
    assert s.count(a)==1,a
    s=s.replace(a,b)

edit("ci.format=i==8?", "ci.format=(i==2||i==3)?VK_FORMAT_R32_UINT:i==8?")
edit("VkDescriptorSetLayoutBinding bindings", """configs[9]={0,0,0,7,2};
    configs[10]={0,0,0,7,3};
    configs[11]={0,0,2,7,4};
    configs[12]={0,0,3,7,4};
    VkDescriptorSetLayoutBinding bindings""")
edit('"LowCS"}','"LowCS","PackCS","StrictCS","DecodeCS"}')
edit("pipe[22]","pipe[25]")
edit("i<22;i++","i<25;i++")
edit('"cache","sym","protect","stable","low","convertProtect","convertLow"',
     '"packed","sym","protect","strict","packNow","convertProtect","strictNow"')
edit("dispatch(14,8); sync(); convert(); submit();","dispatch(14,8); sync(); convert(); dispatch(22,9); sync(); dispatch(23,10); sync(); submit();")
edit('case 3: dispatch(19,7);','case 3: dispatch(24,11);')
edit('case 6: dispatch(12,7);','case 6: dispatch(24,12);')
edit('case 7: dispatch(21,7);','case 7: dispatch(22,9); sync(); dispatch(24,11);')
edit('case 9: convert(); dispatch(21,7);','case 9: dispatch(23,10); sync(); dispatch(24,12);')
p.write_text(s,newline="\n")
with open("entries.txt","a",newline="\n") as f:
    f.write("PackCS\nStrictCS\nDecodeCS\n")
