// Display-referred output bounds only. Input and output are linear, premultiplied.
static const float3 W709 = float3(.2126,.7152,.0722);

float3 fitChroma(float3 rgb, bool soft) {
    precise float y = dot(rgb,W709);
    precise float l = saturate(y);
    if (l<=0 || l>=1) return l.xxx;
    precise float3 d = rgb-y;
    precise float up = max(d.r,max(d.g,d.b));
    precise float down = max(-d.r,max(-d.g,-d.b));
    precise float usage = max(up/(1-l),down/l);
    precise float scale = 1/max(1.0,usage);
    if (soft && usage>.8)
        scale = (1-.04/(usage-.6))/usage;
    return saturate(l+d*scale);
}

float3 correctColor(float3 value,float alpha) {
    if (alpha<=0) return 0;
    precise float3 c = value/alpha;
#if LOOK == 30 || LOOK == 31
    c = (2*c-.18)*1.15+.18;
    precise float gray = dot(c,W709);
    c = gray+1.4*(c-gray);
    precise float y = dot(c,W709);
    precise float2 uv = c.rb-y;
    precise float red = .866025403784*uv.x-.5*uv.y;
    precise float blue = .5*uv.x+.866025403784*uv.y;
    c = y+float3(red,-(.2126*red+.0722*blue)/.7152,blue);
    precise float lum = dot(c,W709);
    if (lum>1) c *= (2-1/lum)/lum;
#if LOOK == 30
    return saturate(c)*alpha;
#else
    return fitChroma(c,false)*alpha;
#endif
#elif LOOK == 35
    precise float y = dot(c,W709);
    precise float rangeRGB = max(c.r,max(c.g,c.b))-min(c.r,min(c.g,c.b));
    return fitChroma(c+.55*(1-saturate(rangeRGB))*(c-y),false)*alpha;
#elif LOOK >= 32 && LOOK <= 34
    c *= 1.23114441334;
    precise float y = dot(c,W709);
    if (y>.75)
        c *= (1-.0625/(y-.5))/y;
    precise float sat = .12;
#if LOOK == 33
    precise float warm = saturate(3*(c.r-max(c.g,c.b)));
    sat *= 1-warm;
#endif
    c += sat*(c-dot(c,W709));
#if LOOK == 34
    c = max(c,0);
    return alpha*c/max(1,max(c.r,max(c.g,c.b)));
#else
    return alpha*fitChroma(c,LOOK==33);
#endif
#else
#error unknown look
#endif
}
