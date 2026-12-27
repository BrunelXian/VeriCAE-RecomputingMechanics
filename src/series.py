"""Exact finite-series determinant test for uniform cantilevers, Tables 1–2.

The unknowns are the initial second and third derivatives. Evaluate the two
right boundary equations directly on truncated series. Do not use trigonometric
roots or paper values to construct the polynomial. Coefficients are ascending
in s = Omega**2 = lambda**4.
"""
from fractions import Fraction as Q
from math import factorial, lcm, gcd
from functools import reduce


def rational(x):
    return Q(str(x))


def _product(a,b):
    c=[Q(0)]*(len(a)+len(b)-1)
    for i,ai in enumerate(a):
        for j,bj in enumerate(b):
            c[i+j]+=ai*bj
    return c


def boundary_polynomial(mu,gamma,delta,degree):
    if type(degree) is not int or not 3<=degree<=240:
        raise ValueError('degree must be 3..240')
    m,g,e=map(rational,(mu,gamma,delta))
    def basis(j):
        M=[Q(0)]*((degree-j)//4+2)
        V=M.copy()
        for i,k in enumerate(range(j,degree+1,4)):
            z=Q(1,factorial(k))
            M[i]+=k*(k-1)*z
            V[i]+=k*(k-1)*(k-2)*z
            M[i+1]-=m*z*(e+(g*g+e*e)*k)
            V[i+1]+=m*z*(1+e*k)
        return M,V
    a,c=basis(2)
    b,d=basis(3)
    poly=[x-y for x,y in zip(_product(a,d),_product(b,c),strict=True)]
    while poly and not poly[-1]:
        poly.pop()
    den=lcm(*(v.denominator for v in poly))
    integer=[int(v*den) for v in poly]
    scale=reduce(gcd,integer)
    return tuple(v//scale for v in integer)


def _interval(poly,a,b):
    # Horner interval enclosure for positive a <= x <= b with common denominator.
    # Integer endpoints return numerator bounds over denom**(len(poly)-1).
    den=lcm(a.denominator,b.denominator)
    x0,x1=int(a*den),int(b*den)
    D=1
    low=high=poly[-1]
    for c in reversed(poly[:-1]):
        D*=den
        low=c*D+low*(x0 if low>=0 else x1)
        high=c*D+high*(x1 if high>=0 else x0)
    return low,high


def _sign(n):
    return 1 if n>0 else -1 if n<0 else 0


def classify(poly,printed,tol=Q(1,2000000)):
    val=rational(printed)
    lo,hi=(val-tol)**4,(val+tol)**4
    if val<=tol:
        raise ValueError('strictly positive interval required')
    left=_sign(_interval(poly,lo,lo)[0])
    right=_sign(_interval(poly,hi,hi)[0])
    low,high=_interval(poly,lo,hi)
    derivative=tuple(k*c for k,c in enumerate(poly) if k) or (0,)
    dl,dh=_interval(derivative,lo,hi)
    monotone=dl>0 or dh<0
    if left*right<=0:
        finding='one' if monotone else 'exists'
    elif low>0 or high<0 or monotone:
        finding='none'
    else:
        finding='unresolved'
    return dict(signs=[left,right],range_signs=[_sign(low),_sign(high)],
                derivative_signs=[_sign(dl),_sign(dh)],finding=finding)


def scan(protocol,start=3,end=64):
    records=[]
    for row in protocol['rows']:
        phys={k:row[k] for k in ('mu','gamma','delta')}
        polynomials={d:boundary_polynomial(**phys,degree=d) for d in range(start,end+1)}
        for mode,num in enumerate(row['target'],1):
            checks={str(d):classify(p,num,rational(protocol['atol'])) for d,p in polynomials.items()}
            included=[int(d) for d,x in checks.items() if x['finding'] in ('one','exists')]
            unresolved=[int(d) for d,x in checks.items() if x['finding']=='unresolved']
            n=row['n']
            records.append(dict(**phys,n=n,mode=mode,printed=num,matched_degrees=included,
                          unresolved=unresolved,literal=checks[str(n-1)],inclusive=checks[str(n)],checks=checks))
    return records
