from pathlib import Path
lab=Path(__file__).resolve().parent
src=Path("../dynamic/dynamic.cpp").read_text()


def edit(a,b):
    global src
    assert src.count(a)==1,a
    src=src.replace(a,b)


edit("bindings[7]","bindings[8]")
edit("i<7;i++) {","i<8;i++) {")
edit("i<6?VK_DESCRIPTOR_TYPE_STORAGE_IMAGE","i<7?VK_DESCRIPTOR_TYPE_STORAGE_IMAGE")
edit("lc.bindingCount=7","lc.bindingCount=8")
edit("VK_DESCRIPTOR_TYPE_STORAGE_IMAGE,36","VK_DESCRIPTOR_TYPE_STORAGE_IMAGE,54")
edit("U imageIndex[]={0,c.now,c.prev,c.old,c.out,c.save};",
     "U imageIndex[]={0,c.now,c.prev,c.old,c.out,c.save,c.prev?c.prev:8};")
edit("j<7;j++)","j<8;j++)")
edit("j==6?0:imageIndex[j]","j==7?0:imageIndex[j]")
edit('"ReuseCS"};','"ReuseCS","SeedCS"};')
edit("pipe[9]","pipe[10]")
edit("i<9;i++){\n        char path","i<10;i++){\n        char path")
edit("dispatch(1,1); sync(); dispatch(2,2); sync(); dispatch(6,5);","dispatch(9,5);")
edit("if(!hit){dispatch(1,slot); sync(); dispatch(2,slot+1); sync();}\n                    dispatch(6,slot+2);",
     "dispatch(hit?6:9,slot+2);")
edit('"ringCold"','"seed"')
Path("seed.cpp").write_text(src,newline="\n")
Path("seed.hlsl").write_text(Path("../dynamic/dynamic.hlsl").read_text()+"\n"+
                             (lab/"Seed.hlsli").read_text(),newline="\n")
