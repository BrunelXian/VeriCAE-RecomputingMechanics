"""Direct analytical IVP test for the reported wedge slope, including all unprinted terms."""
from fractions import Fraction as F
from math import comb, factorial
from .enclosure import Interval,box
from .ledger import require

S=F(16,27)
K=F(800,27)
MASS=F(5,6)
WEIGHTS=(1,8,F(5,2),10)
TICK=F(1,2000000)


def compress(v,scale):
    """Outward fixed-grid endpoints, independent of floating-point rounding."""
    return Interval(F(v.lo*scale//1,scale),-F(-v.hi*scale//1,scale))


def tail(omega,n):
    # Analytic system on |X|<=2. Use |1-X/3|>=1/3 and <=5/3.
    rows=(8,27*WEIGHTS[2]/8,(10+8*S)/WEIGHTS[2],omega.hi**2*F(5,30))
    require(omega.lo>0 and max(rows)<=9,'disk bound unavailable')
    # exp(18) < 10^8 via geometric domination from its 41st term.
    upper=sum(F(18**i,factorial(i)) for i in range(41))+F(18**41,factorial(41))/(1-F(18,42))
    require(upper<10**8,'exp bound')
    # Maximum initial weighted amplitude 10. Sum 2^-j for all j>n.
    return tuple(F(10**9,2**n)*w for w in WEIGHTS)


def solve(omega,slope,*,sensitivity=False,n=96,digits=48):
    require(n>=1 and digits>=10,'invalid arithmetic settings')
    z=omega*omega
    u=[box(0 if sensitivity else 1)]
    r=[box(slope)]
    m=[box(slope)]
    v=[box(0 if sensitivity else -100)]
    require(all(max(abs(a[0].lo),abs(a[0].hi))<=10*w for a,w in zip((u,r,m,v),WEIGHTS)),
            'initial amplitude exceeds majorant')
    coeff=[F(comb(i+2,2),3**i) for i in range(n)]
    for k in range(n):
        def keep(x):
            return compress(x/(k+1),10**digits)
        u.append(keep(r[k]))
        r.append(keep(sum((m[k-i]*coeff[i] for i in range(k+1)),box(0))))
        m.append(keep(v[k]+S*r[k]))
        v.append(keep(z*(u[k]-(u[k-1]/3 if k else box(0)))))
    bounds=tail(omega,n)
    endpoint=[sum(data,box(0))+Interval(-e,e) for data,e in zip((u,r,m,v),bounds)]
    return endpoint


def loads(state,omega):
    y,r,m,v=state
    return v+MASS*omega*omega*y,-m


def residuals(state,omega):
    y,r,m,v=state
    force,moment=loads(state,omega)
    return K*y-force,K*r-moment


def loss(omega,printed,options):
    state=solve(omega,printed,**options)
    y,r,m,v=state
    a,b=loads(state,omega)
    t,s=residuals(state,omega)
    work=y*a+r*b
    # A rank-one PSD K*=ff^T/(f^T u) maps u to f. Another choice is
    # K0+E, with E a traceless symmetric matrix and Ev=f-K0 v.
    require(work.lo>0,'rank-one construction not confirmed')
    norm2=y*y+r*r
    d=(-t*y+s*r)/norm2
    e=(-t*r-s*y)/norm2
    eps2=(t*t+s*s)/norm2
    require(eps2.hi<K*K,'positivity of nearest coupled stiffness not certified')
    # Necessary initial slope from each end condition, using affine dependence on s.
    center=F('16.735')
    seed=solve(omega,center,**options)
    unit=solve(omega,1,sensitivity=True,**options)
    roots=[center-f/g for f,g in zip(residuals(seed,omega),residuals(unit,omega))]
    return dict(u=y,rotation=r,moment=m,shear=v,force_required=a,moment_required=b,
                imbalance_translation=t,imbalance_rotation=s,independent_T=a/y,independent_R=b/r,
                stiffness_work=work,coupled_T=K+d,coupled_cross=e,coupled_R=K-d,distance_squared=eps2,
                initial_slope_from_T=roots[0],initial_slope_from_R=roots[1])
