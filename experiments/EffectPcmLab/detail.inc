        auto src=frame(pass==2?1:0);
        if(pass==2) {
            if constexpr(requires(T& v){v.freeze();}) fx.freeze();
            // Add texture along both axes to exercise local motion estimators.
            float* pixels=src.image().rgba32fData();
            for(int y=0;y<h;++y) for(int x=0;x<w;++x) {
                auto j=4*(y*w+x);
                pixels[j+1]=float((x*13+y*7+x*y*3)%31)/30.f;
            }
            if constexpr(requires(T& v){v.setBlurAmount(.9f);v.setVelocityScale(3.f);}) {
                fx.setBlurAmount(.9f);
                fx.setVelocityScale(3.f);
            }
            if constexpr(requires(T& v){v.setSceneCut(1.);v.setThreshold(.0);}) {
                fx.setSceneCut(1.);
                fx.setThreshold(.0);
            }
            if constexpr(requires(T& v){v.setExposure(1.f);}) fx.setExposure(1.f);
            if constexpr(requires(T& v){v.setBrightness(.3f);}) fx.setBrightness(.3f);
            if constexpr(requires(T& v){v.setHue(90.f);}) fx.setHue(90.f);
            if constexpr(requires(T& v){v.setVibrance(.8f);}) fx.setVibrance(.8f);
            if constexpr(requires(T& v){v.setLiftMaster(.2f);}) fx.setLiftMaster(.2f);
            if constexpr(requires(T& v){v.setShadowAmount(.5f);}) fx.setShadowAmount(.5f);
        }
