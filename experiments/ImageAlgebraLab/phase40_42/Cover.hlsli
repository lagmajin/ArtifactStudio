    if(p.x<int(Size.x*5/8+3)){
        float a=Stage==30 ? .999 : 1.;
        v=float4(float3(.08,.32,.7)*a,a)+(1.-a)*v;
    }
    return v;
