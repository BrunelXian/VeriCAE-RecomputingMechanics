"""Compare the printed polynomial with a continuous mode via a certified spectral gap."""
from decimal import Decimal as D,localcontext
from fractions import Fraction as Q
from functools import lru_cache
from math import lcm
from .wedge import inputs,radius
from .taylor import Expansion,eval_at
from .ritz import solve_case
from .isolation import bounds
from .ledger import require


def sqrt_pair(lo,hi):
    return bounds((lo,hi),'Omega',places=30)


def decimal(x):
    with localcontext() as ctx:
        ctx.prec=23
        return str(D(x.numerator)/D(x.denominator))


def outward(lo,hi,digits=19):
    if lo>hi:
        raise ArithmeticError('bad bounds')
    t=10**digits
    with localcontext() as ctx:
        ctx.prec=digits+20
        return [format(D(a)/t,'f') for a in ((lo*t)//1,-((-hi*t)//1))]


@lru_cache(None)
def entry(i,j,kind):
    n=i+j
    if kind=='m':
        v=Q(1,n+1)-Q(1,3*(n+2))+Q(5,6)
    elif kind=='a':
        v=Q(800,27)*(1+i*j)+100*(n==0)+(i==j==1)
        if i and j:
            v+=Q(16*i*j,27*(n-1))
        if min(i,j)>=2:
            v+=i*(i-1)*j*(j-1)*(Q(1,n-3)-Q(1,n-2)+Q(1,3*(n-1))-Q(1,27*n))
    else:
        raise ValueError('unknown metric')
    require(v>0,'entrywise bound not valid')
    return v


def common(x):
    denominator=lcm(*(q.denominator for q in x))
    return [v.numerator*(denominator//v.denominator) for v in x],denominator


def integral(p,u,w):
    """Integer convolution before integrating. Preserve exact sums for long series."""
    v=[0]*(len(p)+len(u)-1)
    for i,x in enumerate(p):
        if x:
            for j,y in enumerate(u):
                v[i+j]+=x*y
    return sum(a*b*Q(1,i+j+1) for i,a in enumerate(v) for j,b in enumerate(w) if a and b)


def derivative(p):
    return [i*x for i,x in enumerate(p) if i] or [0]


def direct_form(p,u,kind):
    p,pd=common(p)
    u,ud=common(u)
    if kind=='m':
        total=integral(p,u,[1,Q(-1,3)])+Q(5,6)*sum(p)*sum(u)
    elif kind=='a':
        dp,du=derivative(p),derivative(u)
        total=(integral(derivative(dp),derivative(du),[1,-1,Q(1,3),Q(-1,27)])+
               Q(16,27)*integral(dp,du,[1])+100*p[0]*u[0]+dp[0]*du[0]+
               Q(800,27)*(sum(p)*sum(u)+sum(dp)*sum(du)))
    else:
        raise ValueError('unknown metric')
    return total/(pd*ud)


def form(p,u,kind):
    if max(len(p),len(u))>96:
        return direct_form(p,u,kind)
    return sum(x*y*entry(i,j,kind) for i,x in enumerate(p) for j,y in enumerate(u) if x and y)


def perturb(p,r,kind):
    """Enclose change in a quadratic form throughout the independent display bins."""
    second=form(r,r,kind)
    linear=2*sum(s*abs(sum(x*entry(i,j,kind) for i,x in enumerate(p))) for j,s in enumerate(r))
    val=form(p,p,kind)
    require(val>linear and min(r)>=0,'invalid rounding bound')
    return (val-linear,val+linear+second),second


def loss(p,v,kind):
    value=1-form(p,v,kind)**2/(form(p,p,kind)*form(v,v,kind))
    require(0<=value<=1,'invalid angle')
    return value


def trial(z,degree=64,digits=32):
    a,b=Expansion(inputs()).columns(degree)
    p,q=([eval_at(r,z) for r in col] for col in (a,b))
    moment=lambda c:sum(i*(i+99)*x for i,x in enumerate(c))
    slope=-moment(p)/moment(q)
    t=10**digits
    return [Q(round((x+slope*y)*t),t) for x,y in zip(p,q)]


def angle_bounds(p,v,kind,vr,first,second,rounding):
    require(second>first>0 and vr>=first,'invalid Rayleigh ordering')
    # For m-normalized v, m-angle loss is bounded by (R-L1)/(L2-L1),
    # directly using lower bounds on both eigenvalues. a-angle follows
    # from MAC_a = z1/R MAC_m for the same two vectors.
    m_error=(vr-first)/(second-first)
    require(m_error<1,'trial does not resolve the first mode')
    angle_error=m_error if kind=='m' else 1-(first/vr)*(1-m_error)
    central=loss(p,v,kind)
    sin_lower,sin_upper=sqrt_pair(central,central)
    width=sqrt_pair(angle_error,angle_error)[1]
    eps=rounding/form(p,p,kind)
    extra=sqrt_pair(eps,eps)[1]
    def adjusted(d):
        lo=max(Q(0),sin_lower-d)**2
        hi=min(Q(1),sin_upper+d)**2
        return dict(loss=outward(lo,hi,23),mac=outward(1-hi,1-lo,23))
    return dict(against_trial=decimal(central),trial_loss_upper=outward(0,angle_error,26)[1],
          norm_error_ratio_upper=outward(0,extra,21)[1],center=adjusted(width),
          including_coefficient_rounding=adjusted(width+extra))


def solve(printed):
    c=printed['shape']['coefficients']
    require(c[0]=='1' and len(c)==27,'expected normalized printed polynomial')
    p=list(map(Q,c))
    e=[Q(0)]+[radius(k) for k in c[1:]]
    eig=solve_case(inputs(),3,'Omega',levels=(16,32,48,64),radius='1e-17')
    roots=eig['trials'][-1]['roots']
    require(all(r['certified'] for r in roots) and Q(roots[0]['hi'])<Q(roots[1]['lo']),'gap not certified')
    v=trial(Q(roots[0]['mid'])**2)
    ma,aa=form(v,v,'m'),form(v,v,'a')
    rv=aa/ma
    mp,ap=form(p,p,'m'),form(p,p,'a')
    m_box,dm=perturb(p,e,'m')
    a_box,da=perturb(p,e,'a')
    first,second=(Q(r['lo'])**2 for r in roots[:2])
    metrics={k:angle_bounds(p,v,k,rv,first,second,r) for k,r in [('m',dm),('a',da)]}
    center=sqrt_pair(ap/mp,ap/mp)
    freq=sqrt_pair(a_box[0]/m_box[1],a_box[1]/m_box[0])
    original=Q(printed['omega'])
    eps=radius(printed['omega'])
    reference=(original-eps,original+eps)
    delta=outward(freq[0]-reference[1],freq[1]-reference[0])
    return dict(eigen=eig,coefficients=list(map(str,v)),reference_polynomial=list(map(str,p)),
          terms=dict(m=str(mp),a=str(ap),trial_m=str(ma),trial_a=str(aa),trial_rayleigh=str(rv),
               m_box=list(map(str,m_box)),a_box=list(map(str,a_box)),m_square_error=str(dm),a_square_error=str(da)),
          omega=dict(rayleigh=outward(*center),including_rounding=outward(*freq),
               printed=outward(*reference),distance=delta,disjoint=Q(delta[0])>0 or Q(delta[1])<0),
          metrics=metrics)


def against_reference(printed,ref):
    p=list(map(Q,printed['shape']['coefficients']))
    first=list(map(Q,ref['first']))
    require(0<len(first)<=512 and first[0]==1,'independent mode normalization')
    require(len(ref['omega'])>=3,'expected three reference values')
    m,a=form(first,first,'m'),form(first,first,'a')
    return dict(size=len(first),omega=ref['omega'],rayleigh=outward(*sqrt_pair(a/m,a/m)),
          loss={k:decimal(loss(p,first,k)) for k in ('m','a')})


def sharp_frequency(printed):
    """Prove componentwise increase of the energy quotient throughout the printed box."""
    coeffs=printed['shape']['coefficients']
    p=list(map(Q,coeffs))
    h=[Q(0)]+[radius(k) for k in coeffs[1:]]
    lo=[x-r for x,r in zip(p,h,strict=True)]
    hi=[x+r for x,r in zip(p,h,strict=True)]
    z_max=perturb(p,h,'a')[0][1]/perturb(p,h,'m')[0][0]
    lower=[]
    for j in range(1,len(p)):
        # Form entries are positive. M/2 * dR/dp_j = a(p,X^j) - R m(p,X^j).
        am=sum(x*entry(i,j,'a') for i,x in enumerate(lo))
        mm=sum(x*entry(i,j,'m') for i,x in enumerate(hi))
        lower.append(am-z_max*max(0,mm))
    require(min(lower)>0,'cannot establish coordinate monotonicity')
    def ratio(v):
        return direct_form(v,v,'a')/direct_form(v,v,'m')
    left,right=ratio(lo),ratio(hi)
    freq=bounds((left,right),'Omega',places=40)
    top=Q(printed['omega'])+radius(printed['omega'])
    slopes=[]
    for order in (1,2):
        a,b=lo,hi
        for _ in range(order):
            a,b=derivative(a),derivative(b)
        slopes.append([str(sum(a)),str(sum(b))])
    require(all(Q(item[0])>0 for item in slopes),'tip derivative sign is not fixed')
    return dict(gradient_factor_lower=list(map(str,lower)),z_bounds=[str(left),str(right)],
                omega=outward(*freq,32),gap=outward(freq[0]-top,freq[0]-top+Q(1,10**40),32),
                tip_rotation=slopes[0],tip_curvature=slopes[1])


def energy_split(p,w):
    """Euclidean projection in strain energy, evaluated for a specified polynomial w."""
    scale=direct_form(p,w,'a')/direct_form(w,w,'a')
    def split(alpha):
        err=[(p[i] if i<len(p) else 0)-alpha*c for i,c in enumerate(w)]
        total=direct_form(err,err,'a')
        spring=Q(800,27)*sum(derivative(err))**2
        require(0<=spring<=total and total,'invalid component decomposition')
        return dict(scale=decimal(alpha),error_energy=decimal(total),right_turn=decimal(spring),
                    share=decimal(spring/total))
    return dict(optimal=split(scale),left_unit=split(Q(1)))
