import numpy as np


def transform(c,k):
    y = (c @ np.array([.2126,.7152,.0722]))[...,None]
    l = y.clip(0,1)
    r,g,b = np.moveaxis(c,-1,0)
    if k==6: return c*[1.12,1,.86]
    if k==7: return c*[1.04,.9,1.04]
    if k==8: return (c-.025)/.975
    if k==9: return c+.06*(1-l)**2
    if k==10: return c+.32*(l-l*l)
    if k==11: return c-.35*c*l*l
    if k==12:
        t = c.clip(0,1)
        return c+.6*(3*t*t-2*t**3-t)
    if k==13: return np.sign(c)*abs(c)**.8
    if k==14: return np.sign(c)*np.log1p(7*abs(c))/np.log(8)
    if k==15:
        p = c.clip(0)
        return (2.2*p*p+.08*p)/(2.1*p*p+.55*p+.14)
    if k==16: return y+(c-y)*(1+.55*(1-np.ptp(c,axis=-1,keepdims=True).clip(0,1)))
    if k==17: return y+(c-y)*(1-.65*((y-1)/3).clip(0,1))
    if k==18: return c+(2*(r-np.maximum(g,b))).clip(0,1)[...,None]*[.08,-.03,0]
    if k==19: return np.stack([r,.35*g+.65*np.minimum(g,np.maximum(r,b)),b],axis=-1)
    if k==20: return c+(2*(b-np.maximum(r,g))).clip(0,1)[...,None]*[0,.08,-.06]
    if k==21: return c@np.array([[.8,0,.2],[.2,.8,0],[0,.2,.8]])
    if k==22: return np.broadcast_to(y,c.shape)
    if k==23: return y*[1.13,.98,.74]
    if k==24: return (1-l)*[.02,.04,.12]+l*[1,.78,.48]
    if k==25: return c+(1-l)*[-.02,0,.06]+l*[.06,.02,-.03]
    if k==26: return (.6425*c+.3575*y)*(.8+.4*l)
    if k==27: return 1-c
    if k==28:
        v = c-y
        a = l/np.maximum(1e-7,-v.min(-1,keepdims=True))
        b = (1-l)/np.maximum(1e-7,v.max(-1,keepdims=True))
        return l+v*np.minimum(1,np.minimum(a,b))
    if k==29: return .86*c+.055
    raise ValueError(k)
