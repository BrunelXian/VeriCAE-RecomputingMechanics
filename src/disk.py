"""Count roots in a prescribed disk with a strict integer version of Pellet's test."""
from math import comb,gcd
from .isolation import integers


def translated(poly,c,r):
    """Primitive coefficients of P(c+r w), in ascending powers of w."""
    if not (type(c) is int and type(r) is int and r>0):
        raise ValueError('provide integer real center and positive integer radius')
    p=integers(poly)
    return integers([r**j*sum(comb(k,j)*p[k]*c**(k-j) for k in range(j,len(p)))
                     for j in range(len(p))])


def graeffe(p):
    """G(w²)=P(w)P(−w) has roots equal to the squared roots of P."""
    n=len(p)
    result=[0]*n
    for j,a in enumerate(p):
        sign=-1 if j%2 else 1
        result[j]+=sign*a*a
        for k in range(j+2,n,2):
            result[(j+k)//2]+=sign*2*a*p[k]
    d=gcd(*result)
    return tuple(v//d for v in result)


def count(poly,c,r,max_rounds=5):
    """One term strictly dominates the sum of all others on the unit circle.

    If no such term emerges we return unknown, never a guessed root count.
    """
    row=translated(poly,c,r)
    history=[]
    for iteration in range(max_rounds+1):
        i=max(range(len(row)),key=lambda j:abs(row[j]))
        term=abs(row[i])
        rest=sum(map(abs,row))-term
        history.append(dict(power=i,dominates=term>rest,bits=term.bit_length(),
                   share_ppm=(term*10**6)//(term+rest)))
        if term>rest:
            return dict(count=i,rounds=iteration,trace=history)
        if iteration<max_rounds:
            row=graeffe(row)
    return dict(count=None,rounds=max_rounds,trace=history)


def mul(u,v):
    a,b=u
    c,d=v
    return a*c-b*d,a*d+b*c


def gaussian(poly,x,y,radius=1):
    """Sufficient strict count of one in a disk centered off the real line.

    Use the infinity norm below the single term and the 1-norm above the rest.
    Every operation including translation by x+i y is over integers.
    """
    if not all(type(v) is int for v in (x,y,radius)) or not radius>0:
        raise ValueError('integer disk required')
    row=[]
    for a in reversed(integers(poly)):
        row.append((0,0))
        for j in range(len(row)-1,-1,-1):
            left=mul(row[j],(x,y))
            right=mul(row[j-1],(radius,0)) if j else (a,0)
            row[j]=left[0]+right[0],left[1]+right[1]
    bound=max(map(abs,row[1]))
    rest=sum(abs(a)+abs(b) for j,(a,b) in enumerate(row) if j!=1)
    if bound<=rest:
        return None
    return dict(x=x,y=y,radius=radius,lower=str(bound),others_upper=str(rest))


def propose(poly,c,r):
    """Floating-point Newton estimates select a center only. An integer proof is required."""
    row=translated(poly,c,r)
    factor=max(map(abs,row))
    coeff=[v/factor for v in reversed(row)]
    for initial in (0.5j,-0.4+0.6j,0.1j,-0.8+0.5j):
        w=initial
        for _ in range(40):
            f=0
            g=0
            for v in coeff:
                g=g*w+f
                f=f*w+v
            if g==0:
                break
            w-=f/g
            if not abs(w)<4:
                break
            if abs(f/g)<1e-9:
                break
        if abs(w)<1:
            x,y=round(c+w.real*r),round(abs(w.imag)*r)
            if y>1 and (x-c)**2+y**2<(r-1)**2:
                proof=gaussian(poly,x,y)
                if proof:
                    return proof
    return None
