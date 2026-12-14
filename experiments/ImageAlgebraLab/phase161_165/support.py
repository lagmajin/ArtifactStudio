"""Rational single-channel impulse on the blurred input B, away from image edges."""
from fractions import Fraction as F

w = (1,8,28,56,70,56,28,8,1)
k = {(x-4,y-4): F(a*b,256**2) for x,a in enumerate(w) for y,b in enumerate(w)}
assert sum(k.values()) == 1
# Unit excess over threshold at (dx,0); measure the omitted contribution at (0,0).
def omitted(dx):
    g = k.get((dx,0),F(0))/2
    kg = sum(a*k.get((dx-x,-y),0) for (x,y),a in k.items())/2
    return F(7,4)*g-F(3,4)*kg

assert omitted(8)==-F(3,8)*sum(k[4,y]**2 for y in range(-4,5)) and omitted(9)==0
print('offset 8',omitted(8),'offset 9',omitted(9))
