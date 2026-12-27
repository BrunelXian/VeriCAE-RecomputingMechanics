"""Tapered Euler-Bernoulli beam in a complete integrated Legendre basis.

Integer endpoint indices are Hermite DOFs. Internal functions have curvature
P_j(2x-1), j>=2. They and their slopes vanish at both ends. All bilinear
forms are evaluated with exact rational coefficients. A Decimal eigensolve
only proposes intervals: acceptance is by rational inertia bounds.
"""
from decimal import Decimal as D,localcontext
from fractions import Fraction as F
from functools import lru_cache

TAIL=6


def Q(v):
    if isinstance(v,bool):
        raise ValueError('boolean parameter')
    return F(str(v))


def plus(out,j,v):
    out[j]=out.get(j,0)+v


def primitive(p,c=0):
    y={0:F(c)}
    for j,v in p.items():
        a=v/F(2*(2*j+1))
        plus(y,j+1,a)
        plus(y,max(0,j-1),-a if j else a)
    return {j:v for j,v in y.items() if v}


def times_factor(p,a,b):
    """Multiply by a + b*x. No numerical quadrature."""
    y={}
    for j,v in p.items():
        plus(y,j,(a+b/2)*v)
        plus(y,j+1,b*(j+1)*v/(2*(2*j+1)))
        if j:
            plus(y,j-1,b*j*v/(2*(2*j+1)))
    return {j:v for j,v in y.items() if v}


def dot(p,q):
    return sum((x*q[k]/(2*k+1) for k,x in p.items() if k in q),F(0))


def basis(j):
    t=[F(i==j) for i in range(4)]
    y0,v0,y1,v1=t
    curv=({0:v1-v0,1:6*(y0-y1)+3*(v0+v1)} if j<4 else {j-2:F(1)})
    slope=primitive(curv,v0)
    shape=primitive(slope,y0)
    if sum(shape.values())!=y1 or sum(slope.values())!=v1:
        raise ArithmeticError('boundary interpolation failure')
    return curv,slope,shape,t


def dec(v):
    return D(v.numerator)/D(v.denominator)


@lru_cache(maxsize=64)
def _peel(b,h,n):
    """Keep the positive squares fully contained in the Ritz cutoff.

    In the curvature basis let J = P - min(P). Its bandwidth is at most four.
    Eliminate columns 0..n-5 in J alone. Dropping the positive remainder
    changes just the last 4x4 retained block and removes all bending couplings
    across the cut. This avoids bounding a large off-diagonal by min(P) alone.
    """
    c=min(b,F(1))*min(h,F(1))**3
    if b==h==1:
        return ()
    rows=[]
    for i in range(n):
        p=times_factor({i:F(1)},F(1),b-1)
        for _ in range(3):
            p=times_factor(p,F(1),h-1)
        plus(p,i,-c)
        rows.append([p.get(j,F(0))/(2*j+1) for j in range(i+1)])
    for i in range(n-4):
        piv=rows[i][i]
        if piv<=0:
            raise ArithmeticError('nonpositive excess stiffness')
        for r in range(i+1,i+5):
            if rows[r][i]:
                t=rows[r][i]/piv
                for j in range(i+1,r+1):
                    rows[r][j]-=t*rows[j][i]
    return tuple(tuple(row[n-4:]) for row in rows[n-4:])


def assemble(model,n):
    if not 8<=n<=180:
        raise ValueError('use curvature cutoff 8..180')
    b,h,s,t,k=(Q(model[i]) for i in ('ab','ah','S','S1','K'))
    if min(b,h)<=0 or k<0:
        raise ValueError('invalid taper or foundation')
    ratio=b*h**3
    mean=(2*b*h+b+h+2)/6
    dofs=model['left']+model['right']
    if len(dofs)!=4:
        raise ValueError('expected two supports')
    free=[j for j,v in enumerate(dofs) if v!='fixed']
    springs=[(Q(v)*(ratio if j>=2 else 1)) if v!='fixed' else F(0) for j,v in enumerate(dofs)]
    bodies=[tuple(map(Q,model[key])) for key in ('bodyL','bodyR')]
    if min(springs)<0 or any(len(z)!=3 or min(z)<0 for z in bodies):
        raise ValueError('invalid supports or attached bodies')
    entries=free+list(range(4,n+2+TAIL))
    basis_data=[basis(j) for j in entries]
    # Internal modes are exactly banded. End basis functions have degree <=3.
    K=[]
    bend=[]
    M=[]
    bw=0
    for i,(curv,grad,shape,end) in enumerate(basis_data):
        flex=times_factor(curv,F(1),b-1)
        area=times_factor(shape,F(1),b-1)
        for _ in range(3):
            flex=times_factor(flex,F(1),h-1)
        area=times_factor(area,F(1),h-1)
        axial=times_factor(grad,s,t)
        stiffness=[F(0)]*(i+1)
        curvature=[F(0)]*(i+1)
        mass=[F(0)]*(i+1)
        for j in range(max(0,i-9),i+1):
            c,g,y,tr=basis_data[j]
            curvature[j]=dot(flex,c)
            kij=curvature[j]+dot(axial,g)+k*dot(shape,y)
            mij=dot(area,y)
            if i<len(free):
                kij+=sum(x*u*v for x,u,v in zip(springs,end,tr,strict=True))
                for side,(mu,gamma,delta) in enumerate(bodies):
                    r=2*side
                    sign=1 if side else -1
                    zz=(end[r]+sign*delta*end[r+1])*(tr[r]+sign*delta*tr[r+1])
                    mij+=mean*mu*(zz+gamma**2*end[r+1]*tr[r+1])
            if kij or mij:
                bw=max(bw,i-j)
            stiffness[j]=kij
            mass[j]=mij
        K.append(stiffness)
        bend.append(curvature)
        M.append(mass)
    m=len(entries)-TAIL
    if any(K[i][j] or M[i][j] for i in range(m,m+TAIL) for j in range(m-TAIL)):
        raise ArithmeticError('unexpected cross terms')
    return dict(K=K,M=M,m=m,n=n,bw=bw,free=len(free),bend=bend,
                remainder=_peel(b,h,n),
                Imin=min(b,F(1))*min(h,F(1))**3,
                Amax=max(b,F(1))*max(h,F(1)),Smin=min(s,s+t,F(0)),
                mean=mean,ratio=ratio)


def _inertia(K,M,m,bw,z,tail=None):
    a=[[0]*max(0,i-bw)+[K[i][j]-z*M[i][j] for j in range(max(0,i-bw),i+1)]
       for i in range(m)]
    if tail:
        n=tail['n']
        eta=F(1,((2*n-1)*(2*n-3))**2)
        lower=tail['Imin']+tail['Smin']/(2*n-1)**2-z*tail['Amax']*eta
        if lower<=0:
            raise ArithmeticError('tail bound must be positive, refine')
        for i,row in enumerate(tail['remainder']):
            for j,x in enumerate(row):
                a[m-4+i][m-4+j]-=x
        for r in range(m,m+TAIL):
            factor=(2*(r-m+n)+1)/lower
            coupling=[K[r][j]-tail['bend'][r][j]-z*M[r][j] for j in range(m-TAIL,m)]
            for u,v in enumerate(coupling):
                if v:
                    for j in range(u+1):
                        if coupling[j]:
                            a[m-TAIL+u][m-TAIL+j]-=factor*v*coupling[j]
    pivots=[]
    for i in range(m):
        piv=a[i][i]
        if not piv:
            raise ArithmeticError('zero leading pivot')
        pivots.append('-' if piv<0 else '+')
        for r in range(i+1,min(m,i+bw+1)):
            if not a[r][i]:
                continue
            l=a[r][i]/piv
            for j in range(i+1,r+1):
                if a[j][i]:
                    a[r][j]-=l*a[j][i]
    return ''.join(pivots)


def signature(system,value,unit='lambda',lower=False):
    if unit not in ('lambda','Omega') or value<0:
        raise ValueError('invalid eigenvalue coordinate')
    z=Q(value)**(4 if unit=='lambda' else 2)
    return _inertia(system['K'],system['M'],system['m'],system['bw'],z,system if lower else None)


def estimate(system,rank,unit='lambda',cut=None):
    if unit not in ('lambda','Omega'):
        raise ValueError('bad unit')
    cut=system['n'] if cut is None else cut
    m=cut-2+system['free']
    if not 0<rank<=m or not 8<=cut<=system['n']:
        raise ValueError('invalid order or cutoff')
    with localcontext() as ctx:
        ctx.prec=42
        K=[[dec(v) for v in row] for row in system['K'][:m]]
        M=[[dec(v) for v in row] for row in system['M'][:m]]
        def count(x):
            return _inertia(K,M,m,system['bw'],x**(4 if unit=='lambda' else 2)).count('-')
        lo,hi=D(0),D(1)
        for _ in range(32):
            if count(hi)>=rank:
                break
            hi*=2
        else:
            raise ArithmeticError('no finite Ritz bracket')
        while hi-lo>D('1e-19'):
            mid=(hi+lo)/2
            try:
                neg=count(mid)
            except ArithmeticError:
                mid+=(hi-lo)/97
                neg=count(mid)
            if neg>=rank:
                hi=mid
            else:
                lo=mid
        return +(lo+hi)/2


def certify(system,rank,unit='lambda',radius='1e-11',guess=None):
    with localcontext() as ctx:
        ctx.prec=42
        eps=D(radius)
        if eps<=0:
            raise ValueError('nonpositive interval radius')
        x=estimate(system,rank,unit) if guess is None else D(guess)
        center=x.quantize(eps)
        lo,hi=center-eps,center+eps
        left=signature(system,lo,unit,True)
        right=signature(system,hi,unit)
        passed=(left.count('-')==rank-1 and right.count('-')==rank)
        return dict(mode=rank,unit=unit,cut=system['n'],ritz=str(x),mid=str(center),lo=str(lo),
                    hi=str(hi),lower_pivots=left,upper_pivots=right,certified=passed)


def solve_case(params,modes,unit='lambda',levels=(16,28,40,56),radius='1e-11'):
    first,*others=levels
    original=assemble(params,first)
    if '-' in signature(original,0,unit,True):
        raise ArithmeticError('stability not established at zero')
    preview=[str(estimate(original,i,unit)) for i in range(1,modes+1)]
    trials=[]
    for n in others:
        system=assemble(params,n)
        roots=[certify(system,i,unit,radius) for i in range(1,modes+1)]
        trials.append(dict(cut=n,roots=roots))
        if all(r['certified'] for r in roots):
            break
    return dict(inputs=params,unit=unit,initial_cut=first,initial=preview,trials=trials,
                area_mean=str(original['mean']),I_ratio=str(original['ratio']))
