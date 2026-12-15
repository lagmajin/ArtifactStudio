float3 correctColor(float3 value, float alpha) {
    if (alpha <= 0) return 0;
    precise float3 c = value / alpha;
    precise float y = dot(c,float3(.2126,.7152,.0722));
    precise float l = saturate(y);
    precise float hi = max(c.r,max(c.g,c.b));
    precise float lo = min(c.r,min(c.g,c.b));
    precise float3 v;
#if LOOK == 6
    v = c*float3(1.12,1,.86);
#elif LOOK == 7
    v = c*float3(1.04,.90,1.04);
#elif LOOK == 8
    v = (c-.025)/.975;
#elif LOOK == 9
    v = c+.06*(1-l)*(1-l);
#elif LOOK == 10
    v = c+.32*l*(1-l);
#elif LOOK == 11
    v = c*(1-.35*l*l);
#elif LOOK == 12
    precise float3 t = saturate(c);
    v = c+.6*t*(1-t)*(2*t-1);
#elif LOOK == 13
    v = sign(c)*pow(abs(c),.8);
#elif LOOK == 14
    v = sign(c)*log2(1+7*abs(c))/3;
#elif LOOK == 15
    precise float3 f = max(c,0);
    v = f*(2.2*f+.08)/(f*(2.1*f+.55)+.14);
#elif LOOK == 16
    v = c+.55*(1-saturate(hi-lo))*(c-y);
#elif LOOK == 17
    v = c+(y-c)*(.65*saturate((y-1)/3));
#elif LOOK == 18
    v = c+float3(.08,-.03,0)*saturate(2*(c.r-max(c.g,c.b)));
#elif LOOK == 19
    v = c;
    v.g -= .65*max(0,c.g-max(c.r,c.b));
#elif LOOK == 20
    v = c+float3(0,.08,-.06)*saturate(2*(c.b-max(c.r,c.g)));
#elif LOOK == 21
    v = .8*c+.2*c.gbr;
#elif LOOK == 22
    v = y.xxx;
#elif LOOK == 23
    v = y*float3(1.13,.98,.74);
#elif LOOK == 24
    v = lerp(float3(.02,.04,.12),float3(1,.78,.48),l);
#elif LOOK == 25
    v = c+lerp(float3(-.02,0,.06),float3(.06,.02,-.03),l);
#elif LOOK == 26
    v = lerp(c, .55*y+.45*c,.65)*(1+.4*(l-.5));
#elif LOOK == 27
    v = 1-c;
#elif LOOK == 28
    precise float scale = min(1,min(l/max(1e-7,y-lo),(1-l)/max(1e-7,hi-y)));
    v = l+(c-y)*scale;
#elif LOOK == 29
    v = .86*c+.055;
#else
#error unknown look
#endif
    return v*alpha;
}
