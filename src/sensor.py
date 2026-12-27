"""Analytic Green-function checks and exact linear bounds for the B01 probes.

No solver or answer sheet is imported here. Coordinates are s=x/L.
Rows act on (w0, L theta0, c, c a4,...,c a8), c=q L^4/(8 E I).
After multiplying rotations by L, every observation has units of length.
"""
from fractions import Fraction as Q
from functools import lru_cache

N=16
ALL=tuple(k+str(i) for k in ('w','t') for i in range(N+1))
VARIABLES=('w0','L_theta0','c','c_a4','c_a5','c_a6','c_a7','c_a8')


def dot(x,y):
    return sum(a*b for a,b in zip(x,y,strict=True))


@lru_cache(None)
def legendre(n):
    """P_n(2s-1) from its three-term recursion, ascending powers of s."""
    if n==0:
        return (Q(1),)
    if n==1:
        return (Q(-1),Q(2))
    a=legendre(n-1)
    b=legendre(n-2)
    vals=[Q(0)]*(n+1)
    for i,x in enumerate(a):
        vals[i]-=(2*n-1)*x
        vals[i+1]+=2*(2*n-1)*x
    for i,x in enumerate(b):
        vals[i]-=(n-1)*x
    return tuple(x/n for x in vals)


def green(x,j,slope=False):
    """Integrate the unit-force flexibility over [0,x] and [x,1]."""
    total=Q(0)
    for i,a in enumerate(legendre(j)):
        # On the left of x, kernel = t² (3x-t) / 6.
        # On the right, kernel = x² (3t-x) / 6.
        l=x**(i+3)/(i+3)
        r=(1-x**(i+1))/(i+1)
        s=(1-x**(i+2))/(i+2)
        if slope:
            total+=a*(l+2*x*s-x*x*r)/2
        else:
            total+=a*(3*x*l-x**(i+4)/(i+4)+x*x*(3*s-x*r))/6
    return 8*total


@lru_cache(None)
def row(channel):
    if channel not in ALL:
        raise ValueError('unrecognized channel')
    x=Q(int(channel[1:]),N)
    slope=channel[0]=='t'
    return (Q(0) if slope else Q(1),Q(1) if slope else x,
           *(green(x,j,slope) for j in [0,4,5,6,7,8]))


def invert(rows):
    n=len(rows)
    if not n or not all(len(r)==n for r in rows):
        raise ValueError('expected a square matrix')
    m=[list(map(Q,r))+[Q(i==j) for i in range(n)] for j,r in enumerate(rows)]
    for i in range(n):
        k=next((j for j in range(i,n) if m[j][i]),None)
        if k is None:
            raise ValueError('unidentifiable measurement design')
        m[k],m[i]=m[i],m[k]
        pivot=m[i][i]
        m[i]=[v/pivot for v in m[i]]
        for j in range(n):
            if j!=i:
                m[j]=[a-m[j][i]*b for a,b in zip(m[j],m[i],strict=True)]
    return [r[n:] for r in m]


def state(params,translation,rotation,weights):
    L,b,h,E,q=(Q(str(params[k])) for k in ('L','b','h','E','q'))
    c=q*L**4*12/(8*E*b*h**3)
    A=Q(0) if translation is None else q*L/Q(str(translation))
    B=Q(0) if rotation is None else q*L**3/(2*Q(str(rotation)))
    return [A,B,c]+[c*Q(weights.get(str(j),'0')) for j in range(4,9)]


def scale(channel,length):
    return Q(length) if channel.startswith('t') else Q(1)


def field(v,length):
    return {key:dot(row(key),v)/scale(key,length) for key in ALL}


def radius(channel):
    return Q(1,2*10**(10 if channel.startswith('t') else 7))


def transfer(measured,length):
    """Transform independent measurement boxes, retaining correlations in each downstream row."""
    cols=list(measured)
    if len(cols)!=8 or set(cols)-set(ALL):
        raise ValueError('eight distinct displacement or rotation readings required')
    inverse=invert([row(k) for k in cols])
    center=[Q(measured[k])*scale(k,length) for k in cols]
    half=[radius(k)*scale(k,length) for k in cols]

    def image(v):
        u=dot(v,center)
        d=dot(map(abs,v),half)
        return (u-d,u+d)

    solution={k:image(r) for k,r in zip(VARIABLES,inverse,strict=True)}
    if solution['c'][0]<=0:
        raise ValueError('insufficient precision to bound modulus')
    cols_inv=list(zip(*inverse,strict=True))
    prediction={}
    for k in ALL:
        if k in measured:
            continue
        coeffs=[dot(row(k),v)/scale(k,length) for v in cols_inv]
        prediction[k]=image(coeffs)
    return solution,prediction


def coeff_bounds(solution):
    lo,hi=solution['c']
    if lo<=0 or hi<lo:
        raise ValueError('invalid scale')
    result={}
    for k in range(4,9):
        a,b=solution[f'c_a{k}']
        vals=[a/lo,a/hi,b/lo,b/hi]
        result[str(k)]=(min(vals),max(vals))
    return result


def row_result(observed,reference,atol,rtol):
    error=abs(observed-reference)
    bound=Q(str(atol))+abs(reference)*Q(str(rtol))
    return dict(actual=str(observed),reference=str(reference),error=str(error),bound=str(bound),ok=error<=bound)
