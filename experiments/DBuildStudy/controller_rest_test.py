from controller_rest import *
qt=Path('C:/vcpkg/installed/x64-windows/debug')
import os
os.environ['PATH']=str(qt/'bin')+';'+os.environ['PATH']
for variant,src in [('old',read('RasterEffects')),('new',(work/'new/Drawing.cpp').read_text(encoding='utf8'))]:
    mask=re.search(r'  struct EffectMaskDescriptor \{.*?\n  \};',src,re.S)[0]
    conversion=re.search(r'cv::Mat compositionQImageToCvMat\(.*?\n\}',src,re.S)[0]
    code="""#include <array>
#include <QImage>
#include <opencv2/core.hpp>
#include <opencv2/imgproc.hpp>
""" + mask+'\n'+conversion+"""
int main(){
    for(int bits=0;bits<16;bits++){
        float value=0.5f;
        EffectMaskDescriptor d;
        d.primaryData=(bits&1)?&value:nullptr;
        d.additionalCount=(bits&2)?1:0;
        d.regionEnabled=bits&4;
        d.mix=(bits&8)?0.5f:1.f;
        if(d.isActive()!=(bits!=0)||d.isValid()!=d.isActive())return 1;
    }
    unsigned char rgb[8]={1,2,3,4,5,6,0,0};
    auto pixels=compositionQImageToCvMat(QImage(rgb,2,1,8,QImage::Format_RGB888));
    if(pixels.rows!=1||pixels.cols!=2||pixels.channels()!=3)return 2;
    if(pixels.at<cv::Vec3b>(0,0)!=cv::Vec3b(3,2,1)||pixels.at<cv::Vec3b>(0,1)!=cv::Vec3b(6,5,4))return 3;
    return 0;
}
"""
    path1=work/(variant+'Test.cpp')
    path1.write_text(code,encoding='utf8')
    rsp=path1.with_suffix('.rsp')
    rsp.write_text(settings('RasterEffects')[0])
    obj=path1.with_suffix('.obj')
    exe=path1.with_suffix('.exe')
    sp.run(['clang-cl','/nologo','/w','@'+str(rsp),'/c',path1,'/Fo'+str(obj)],check=True)
    sp.run(['C:/Program Files/Microsoft Visual Studio/18/Community/VC/Tools/Llvm/x64/bin/lld-link.exe','/out:'+str(exe),'/libpath:'+str(qt/'lib'),obj,'Qt6Cored.lib','Qt6Guid.lib','opencv_core4d.lib','opencv_imgproc4d.lib','/subsystem:console'],check=True)
    sp.run([exe],check=True)
    print(variant,'OK')
