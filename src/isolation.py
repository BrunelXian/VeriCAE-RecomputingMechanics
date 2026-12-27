"""Positive real roots of a finite beam characteristic polynomial.

Use dyadic subdivision and Descartes' rule after a Mobius change of
variable. All decisions (including root order) are by integer arithmetic.
Coefficients are in ascending order, z = Omega**2 = lambda**4.
"""
from fractions import Fraction as Q
from math import comb,gcd,lcm,isqrt
from functools import lru_cache,reduce


def integers(p):
    p=list(p)
    while p and not p[-1]:
        p.pop()
    if not p:
        raise ArithmeticError('identically zero characteristic polynomial')
    den=lcm(*(x.denominator for x in p))
    c=[x.numerator*(den//x.denominator) for x in p]
    scale=reduce(gcd,c)
    return tuple(v//scale for v in c)


@lru_cache(maxsize=256)
def binomials(n):
    return tuple(tuple(comb(n-i,j-i) for i in range(j+1)) for j in range(n+1))


def changes(p):
    # (1+t)^n P(t/(1+t)), t>0 corresponds exactly to 0<x<1.
    signs=0
    last=0
    for row in binomials(len(p)-1):
        b=sum(v*w for v,w in zip(row,p))
        if b:
            sign=1 if b>0 else -1
            signs+=int(last==-sign)
            last=sign
            if signs>1:
                return 2
    return signs


def split(p):
    n=len(p)-1
    left=[a<<(n-i) for i,a in enumerate(p)]
    # 2^n P((1+x)/2) is the unit translation of 2^n P(x/2).
    right=[sum(x*y for x,y in zip(row,reversed(left))) for row in binomials(n)]
    return left,right[::-1]


def sign(p,x,bits):
    """Sign of P(x/2^bits)."""
    if bits<=0:
        x=x<<(-bits)
        bits=0
    y=p[-1]
    for k,a in enumerate(reversed(p[:-1]),1):
        y=y*x+(a<<(bits*k))
    return (y>0)-(y<0)


def refine(p,num,bits,precision,initial):
    # The interval is (num, num+1)/2^bits. There is exactly one
    # simple interior root. initial is the sign just right of its left end.
    while bits<precision:
        bits+=1
        num*=2
        mid=sign(p,num+1,bits)
        if not mid:
            x=Q(num+1,1<<max(0,bits))*(1<<max(0,-bits))
            return x,x
        num+=int(mid==initial)
    return Q(num,1<<bits),Q(num+1,1<<bits)


def isolate(poly,count,*,bits=48,horizon=20,depth=180):
    """First count distinct positive roots up to 2^horizon. Fail on multiple roots."""
    if type(count) is not int or count<1 or not 0<=horizon<=64 or not 1<=bits<=512:
        raise ValueError('invalid root request')
    p=integers(poly)
    if len(p)==1:
        return []
    deriv=[i*a for i,a in enumerate(p) if i]
    def exact(n,b):
        if not sign(deriv,n,b):
            raise ArithmeticError('multiple positive root')
        x=Q(n,1<<max(0,b))*(1<<max(0,-b))
        return x,x
    def visit(c,n,b):
        v=changes(c)
        if not v:
            return
        if v==1:
            first=next(x for x in c if x)
            yield refine(p,n,b,bits,1 if first>0 else -1)
            return
        if b>=depth:
            raise ArithmeticError('unresolved cluster or multiple positive root')
        left,right=split(c)
        yield from visit(left,2*n,b+1)
        if right[0]==0:
            yield exact(2*n+1,b+1)
        yield from visit(right,2*n+1,b+1)
    result=[]
    for pair in visit([v<<(i*horizon) for i,v in enumerate(p)],0,-horizon):
        result.append(pair)
        if len(result)==count:
            break
    if len(result)<count and not sign(p,1,-horizon):
        result.append(exact(1,-horizon))
    return result


def bounds(pair,unit,places=24):
    """Outward rounding, equiv. to floor/ceil scaled square or fourth root."""
    if unit not in ('Omega','lambda','z') or places<1:
        raise ValueError('invalid scale')
    lo,hi=pair
    if not 0<=lo<=hi:
        raise ValueError('invalid root interval')
    scale=10**places
    exponent={'z':1,'Omega':2,'lambda':4}[unit]
    factor=scale**exponent
    def floor_scaled(z):
        val=z.numerator*factor//z.denominator
        if exponent>=2:
            val=isqrt(val)
        if exponent==4:
            val=isqrt(val)
        return val
    a,b=floor_scaled(lo),floor_scaled(hi)
    if b**exponent*hi.denominator<hi.numerator*factor:
        b+=1
    return Q(a,scale),Q(b,scale)


def verdict(pair,reference,radius=Q(1,2000000)):
    x=Q(str(reference))
    a,b=pair
    if a>b or radius<0:
        raise ValueError('invalid interval')
    if x-radius<=a and b<=x+radius:
        return 'support'
    if a>x+radius or b<x-radius:
        return 'difference'
    return 'unresolved'


def distance(a,b):
    return max(Q(0),a[0]-b[1],b[0]-a[1]),max(a[1]-b[0],b[1]-a[0])
