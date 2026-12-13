    auto* reference=static_cast<float*>(std::malloc(bytes));
    auto* prev=static_cast<double*>(std::malloc(bytes*2));
    if(!reference || !prev) return 20;
    auto srgb=[](double v){
        v=std::clamp(v,0.,1.);
        return v<=.0031308 ? 12.92*v : 1.055*std::pow(v,1./2.4)-.055;
    };
    for(U variant=1;variant<9;variant++){
        double display[4]{},maxRgb=0,maxAlpha=0,dt=0,da=0;
        bool identical=true;
        for(U t=16;t<=17;t++) {
            params.frame=t;
            params.start=0;
            params.gain=.73f;
            params.warp=1;
            *static_cast<Params*>(mapped)=params;
            for(U mode:{0u,variant}){
                begin(); sync();
                if(!mode){
                    dispatch(0,0); sync(); dispatch(1,1); sync();
                    dispatch(2,2); sync(); dispatch(3,3);
                }else if(mode==8){
                    convert(); dispatch(8,7);
                }else dispatch(mode+3,7);
                sync();
                vkCmdCopyImageToBuffer(cmd,img[7],general,buf,1,&region);
                VkMemoryBarrier mb{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
                mb.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT;
                mb.dstAccessMask=VK_ACCESS_HOST_READ_BIT;
                vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_HOST_BIT,0,1,&mb,0,nullptr,0,nullptr);
                submit();
                if(!mode) std::memcpy(reference,data,bytes);
            }
            if(std::memcmp(reference,data,bytes)) identical=false;
            for(U i=0;i<w*h*4;i+=4){
                double a=reference[i+3],b=data[i+3];
                for(U j=0;j<4;j++){
                    double x=reference[i+j],y=data[i+j];
                    double e=y-x;
                    if(!std::isfinite(e)) return 21;
                    auto& peak=j==3?maxAlpha:maxRgb;
                    peak=std::max(peak,std::abs(e));
                    if(t==17) {
                        auto& motion=j==3?da:dt;
                        motion=std::max(motion,std::abs(e-prev[i+j]));
                    }
                    prev[i+j]=e;
                    if(j==3 || (e==0 && a==b)) continue;
                    for(U z=0;z<4;z++){
                        const double scale=z>=2?1./64:1.;
                        double r=(x+(z%2)*(1-a))*scale;
                        double s=(y+(z%2)*(1-b))*scale;
                        if(12.93*std::abs(r-s)+1e-7<=display[z]) continue;
                        display[z]=std::max(display[z],std::abs(srgb(r)-srgb(s)));
                    }
                }
            }
        }
        std::printf("%s %d %.12g %.12g %.12g %.12g %.12g %.12g %.12g %.12g\n",
            modes[variant],int(identical),maxRgb,maxAlpha,dt,da,display[0],display[1],display[2],display[3]);
        std::fflush(stdout);
    }
    std::free(reference);
    std::free(prev);
