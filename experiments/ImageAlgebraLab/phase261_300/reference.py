import numpy as np

weights = np.array([.2126,.7152,.0722])
names = """Cool shadows|Warm mids|Warm highlights|RGB lift|Lift gamma gain
RGB bows|RGB cubic|Luma cubic|Flat top curve|Luma gain curve
Red to orange|Green desaturation|Blue lift|Cyan to blue|Yellow saturation
Warm mask|Protected saturation|Warm lift|Selective warm|Blue extraction
RGB Reinhard|Luma Reinhard|White point 4|Peak normalization|Soft knee
Faded violet|Muted amber|Amber monochrome|Cross curves|Print shoulder
Mean exposure|Median exposure|Highlight exposure|Gray world|Bright white balance
Three-way stack|Protected Reinhard|Curve shoulder|Auto warm contrast|Auto protected shoulder""".replace('\n','|').split('|')


def estimate(frame,k):
    if k not in (291,292,293,294,295,299,300):
        return np.ones(3)
    opaque = frame[frame[...,3]>.99].astype(float)
    rgb = opaque[:,:3]/opaque[:,3:]
    y = rgb@weights
    if k in (294,295):
        avg = (rgb if k==294 else rgb[y>=np.percentile(y,95)]).mean(0)
        return np.clip((avg@weights)/np.maximum(avg,.001),.5,2)
    level = np.median(y) if k==292 else np.percentile(y,99) if k==293 else y.mean()
    return np.full(3,np.clip((.9 if k==293 else .18)/max(level,.001),.25,4))


def transform(c,k,gain):
    y = (c@weights)[...,None]
    l = y.clip(0,1)
    s,m = (1-l)**2,4*(l-l*l)
    p,t = c.clip(0),c.clip(0,1)
    q = t-t*t
    r,g,b = np.split(c,3,axis=-1)
    def mask(a,b,d):
        return np.clip(4*(a-np.maximum(b,d)),0,1)
    skin = np.clip(8*(r-g),0,1)*np.clip(12*(g-b),0,1)*np.clip(2-3*(r-g),0,1)
    warm = [.04,.01,-.03]
    if k==261: return c+s*[-.01,.005,.035]
    if k==262: return c+m*warm
    if k==263: return c+l**2*[.06,.02,-.02]
    if k==264: return c*[.97,.99,.96]+[.03,.01,.04]
    if k==265:
        u = c+.02*(1-c)
        return np.sign(u)*abs(u)**[.91,.96,1.05]*[1.07,1,.94]
    if k==266: return c+q*[.32,-.12,-.25]
    if k==267: return c+.8*(3*t*t-2*t**3-t)
    if k==268: return c+.72*l*(1-l)*(l-.5)
    if k==269: return c+.24*np.minimum(.25,np.minimum(t,1-t))
    if k==270: return c*(1+.42*(1-l)*(l-.25))
    if k==271: return c+mask(r,g,b)*[-.06,.08,0]
    if k==272: return c+.55*mask(g,r,b)*(y-c)
    if k==273: return c+.08*mask(b,r,g)
    if k==274: return c+np.clip(4*(np.minimum(g,b)-r),0,1)*[0,-.05,.07]
    if k==275: return c+.32*np.clip(4*(np.minimum(r,g)-b),0,1)*(c-y)
    if k==276: return np.broadcast_to(skin,c.shape)
    if k==277: return c+.35*(1-skin)*(c-y)
    if k==278: return c+.14*(1-l)*skin
    if k==279: return skin*c+(1-skin)*y
    if k==280: return c*mask(b,r,g)
    if k==281: return 1-1/(1+p)
    if k==282: return c/(1+y.clip(0))
    if k==283: return (p+p*p/16)/(1+p)
    if k==284: return c/np.maximum(1,c.max(-1,keepdims=True))
    if k==285: return c*(1-.16/np.maximum(.4,y-.2))/np.maximum(.6,y)
    if k==286: return .9*c+.04+s*[.02,0,.04]
    if k==287: return .55*y+.45*c+m*warm
    if k==288: return np.broadcast_to(.45*(r+g)+.1*b,c.shape)
    if k==289: return c+q*(2*t-1)*[.7,.4,-.4]
    if k==290: return 1-.8/(.8+p)+[.025,.012,.008]
    if 291<=k<=295: return c*gain
    if k==296: return (c+.025*s)*[1.06,1,.94]+m*warm
    if k==297: return (c+.25*(1-skin)*(c-y))/(1+y.clip(0))
    if k==298: return 1-1/(1+p+.3*q)
    if k==299: return gain*(c+.12*m*(l-.5)+l*warm)
    if k==300:
        a = gain*c
        h = (a@weights)[...,None]
        return (a+.16*(1-skin)*(a-h))*(1-.09/np.maximum(.3,h-.4))/np.maximum(.7,h)
    raise ValueError(k)
