    if(!timing){
        auto* ref=static_cast<float*>(std::malloc(bytes));CHECK(ref);
        for(int i=0;i<9;++i){
            const float poison[4]={-100,-100,-100,-100};
            ctx->ClearRenderTarget(output->GetDefaultView(TEXTURE_VIEW_RENDER_TARGET),poison,transition);
            draw(i);
            ctx->CopyTexture(CopyTextureAttribs{output,transition,stage,transition});
            ctx->WaitForIdle();
            MappedTextureSubresource map;
            ctx->MapTextureSubresource(stage,0,0,MAP_READ,MAP_FLAG_DO_NOT_WAIT,nullptr,map);
            CHECK(map.pData);
            double signal[4]{},error[4]{},peak[4]{},regionSum[4]{},regionMax[4]{};
            unsigned counts[4]{};
            for(Uint32 y=0;y<h;++y){
                auto row=reinterpret_cast<const float*>(static_cast<const char*>(map.pData)+map.Stride*(y/sy[i]));
                auto dst=ref+size_t(y)*w*4;
                if(i==0)std::memcpy(dst,row,16*w);
                if(i<3)CHECK(!std::memcmp(dst,row,16*w));
                for(Uint32 x=0;x<w;++x){
                    auto in=pixels+4*(x+y*w);
                    auto a=row+4*(x/sx[i]);
                    auto r=dst+4*x;
                    CHECK(a[3]>=0 && a[3]<=1);
                    double se=0,m=0;
                    for(int c=0;c<4;++c){
                        CHECK(std::isfinite(a[c]) && a[c]!=-100);
                        double d=double(a[c])-r[c],v=double(in[c])-r[c];
                        signal[c]+=v*v;error[c]+=d*d;
                        peak[c]=std::max(peak[c],std::abs(d));
                        se+=d*d;m=std::max(m,std::abs(d));
                    }
                    bool mask[]={x<8||y<8||x+8>=w||y+8>=h,in[0]>1,in[3]<1,x%113==y%113};
                    for(int k=0;k<4;++k)if(mask[k]){
                        ++counts[k];regionSum[k]+=se;regionMax[k]=std::max(regionMax[k],m);
                    }
                }
            }
            ctx->UnmapTextureSubresource(stage,0,0);
            for(int k=0;k<4;++k){
                std::printf("quality %d %d %.17g %.17g %.17g %u %.17g %.17g\n",
                    i,k,signal[k],error[k],peak[k],counts[k],regionSum[k],regionMax[k]);
            }
        }
        std::free(ref);
    }
    for(int repeat=0;repeat<2 && frames;repeat++){
        for(Uint32 t=0;t<frames+10;t++){
            double ms[9]{};
            for(int j=0;j<9;j++){
                int k=(j+t+repeat*4)%9;
                ms[k]=draw(k);
            }
            if(t>=10){
                std::printf("frame %d %u",repeat,t-10);
                for(double v:ms)std::printf(" %.9f",v);
                std::printf("\n");
            }
            ctx->FinishFrame();
        }
    }
    std::free(pixels);
    return 0;
}
