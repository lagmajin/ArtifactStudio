// Linear Rec.709. AUTO is estimated once per input before dispatch.
float3 correctColor(float3 rgb, float alpha) {
    if (alpha<=0) return 0;
    precise float3 c = rgb/alpha;
    precise float y = dot(c,float3(.2126,.7152,.0722));
    precise float l = saturate(y);
    precise float shadow = (1-l)*(1-l);
    precise float mid = 4*l*(1-l);
    precise float3 p = max(c,0);
    precise float3 t = saturate(c);
    precise float3 arc = t*(1-t);
    precise float3 key = saturate(4*(c-max(c.gbr,c.brg)));
    precise float skin = saturate(8*(c.r-c.g))*saturate(12*(c.g-c.b))*saturate(2-3*(c.r-c.g));
    precise float3 warm = float3(.04,.01,-.03);
    precise float3 v = c;
#if LOOK == 261
    v += shadow*float3(-.01,.005,.035);
#elif LOOK == 262
    v += mid*warm;
#elif LOOK == 263
    v += l*l*float3(.06,.02,-.02);
#elif LOOK == 264
    v = c+(1-c)*float3(.03,.01,.04);
#elif LOOK == 265
    float3 u = c*.98+.02;
    v = sign(u)*pow(abs(u),float3(.91,.96,1.05))*float3(1.07,1,.94);
#elif LOOK == 266
    v += arc*float3(.32,-.12,-.25);
#elif LOOK == 267
    v += arc*(2*t-1)*.8;
#elif LOOK == 268
    v += .18*mid*(l-.5);
#elif LOOK == 269
    v += .24*(min(t,.25)-max(0,t-.75));
#elif LOOK == 270
    v *= 1+.42*(1-l)*(l-.25);
#elif LOOK == 271
    v += key.r*float3(-.06,.08,0);
#elif LOOK == 272
    v += key.g*(y-c)*.55;
#elif LOOK == 273
    v += key.b*.08;
#elif LOOK == 274
    v += saturate(4*(min(c.g,c.b)-c.r))*float3(0,-.05,.07);
#elif LOOK == 275
    v += saturate(4*(min(c.r,c.g)-c.b))*(c-y)*.32;
#elif LOOK == 276
    v = skin.xxx;
#elif LOOK == 277
    v += (1-skin)*(c-y)*.35;
#elif LOOK == 278
    v += skin*.14*(1-l);
#elif LOOK == 279
    v = y+skin*(c-y);
#elif LOOK == 280
    v = key.b*c;
#elif LOOK == 281
    v = p/(1+p);
#elif LOOK == 282
    v = c/(1+max(y,0));
#elif LOOK == 283
    v = p*(1+p/16)/(1+p);
#elif LOOK == 284
    v = c/max(1,max(c.r,max(c.g,c.b)));
#elif LOOK == 285
    float x = max(0,y-.6);
    v *= (.6+x/(1+2.5*x))/max(.6,y);
#elif LOOK == 286
    v = .9*c+.04+shadow*float3(.02,0,.04);
#elif LOOK == 287
    v = y+(c-y)*.45+mid*warm;
#elif LOOK == 288
    v = dot(c,float3(.45,.45,.1)).xxx;
#elif LOOK == 289
    v += arc*(2*t-1)*float3(.7,.4,-.4);
#elif LOOK == 290
    v = p/(.8+p)+float3(.025,.012,.008);
#elif LOOK >= 291 && LOOK <= 295
    v *= AUTO;
#elif LOOK == 296
    v = (c+shadow*.025)*float3(1.06,1,.94)+mid*warm;
#elif LOOK == 297
    v = (c+.25*(1-skin)*(c-y))/(1+max(y,0));
#elif LOOK == 298
    v = (p+arc*.3)/(1+p+arc*.3);
#elif LOOK == 299
    v = (c+.12*mid*(l-.5)+warm*l)*AUTO;
#elif LOOK == 300
    float3 a = c*AUTO;
    float b = dot(a,float3(.2126,.7152,.0722));
    float z = max(0,b-.7);
    v = (a+.16*(1-skin)*(a-b))*(.7+z/(1+z/.3))/max(.7,b);
#endif
    return v*alpha;
}
