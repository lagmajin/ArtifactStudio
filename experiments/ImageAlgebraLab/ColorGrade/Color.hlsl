float3 correctColor(float3 value, float alpha) {
#if LOOK == 0
    return value;
#else
    if (alpha <= 0) return 0;
    precise float3 rgb = value;
    const float3 weights = float3(.2126, .7152, .0722);
#if LOOK == 1 || LOOK == 5
    rgb = (2.0 * rgb - .18 * alpha) * 1.15 + .18 * alpha;
#endif
#if LOOK == 2 || LOOK == 5
    precise float gray = dot(rgb, weights);
    rgb = gray + 1.4 * (rgb - gray);
#endif
#if LOOK == 3 || LOOK == 5
    precise float y = dot(rgb, weights);
    precise float2 uv = rgb.rb - y;
    precise float red = .866025403784 * uv.x - .5 * uv.y;
    precise float blue = .5 * uv.x + .866025403784 * uv.y;
    rgb = y + float3(red, -(.2126 * red + .0722 * blue) / .7152, blue);
#endif
#if LOOK == 4 || LOOK == 5
    precise float lum = dot(rgb, weights);
    if (lum > alpha)
        rgb *= (alpha / lum) * (2.0 - alpha / lum);
#endif
    return rgb;
#endif
}
