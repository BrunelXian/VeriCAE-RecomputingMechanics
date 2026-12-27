"""Certify a change in the ordinal of finite-series roots as only tip mass varies."""
from fractions import Fraction as Q
from math import comb
from .taylor import Expansion,prod,lin,eval_at
from .isolation import integers,sign,isolate,bounds
from .disk import translated
from . import band,ritz
from .ledger import require

PLAN='inputs/CHANGE_origin.json'
LEFT=Q(4,5)
RIGHT=Q(9173,10000)
LIMIT=2**20


def derivative(p):
    return tuple(j*v for j,v in enumerate(p) if j)


def descent(p,a,b):
    """Signs of (1+t)^n P((a+b t)/(1+t)), for t>0, with full variation count."""
    row=translated(p,a,b-a)
    n=len(row)-1
    signs=[]
    for k in range(n+1):
        s=sum(row[j]*comb(n-j,k-j) for j in range(k+1))
        signs.append('+' if s>0 else '-' if s<0 else '0')
    clean=[s for s in signs if s!='0']
    return dict(signs=''.join(signs),variations=sum(x!=y for x,y in zip(clean,clean[1:])))


def normalize(params,mu):
    require(params['bodyR'][1:]==[0,0],'translational body only')
    return dict(params,bodyR=[str(mu),0,0])


def determinant(params,mu,p=117):
    # At the right tip only the shear row contains mu. The two initial columns do not.
    engine=Expansion(normalize(params,mu))
    return next(engine.determinants(engine.columns(p),start=p))[1]


def pieces(params):
    f=determinant(params,0)
    g=lin((1,determinant(params,1)),(-1,f))
    for mu in (LEFT,RIGHT):
        require(determinant(params,mu)==lin((1,f),(mu,g)),'nonaffine tip-mass dependence')
    w=lin((1,prod(f,derivative(g))),(-1,prod(derivative(f),g)))
    return f,g,w


def regions(f,g,w):
    p=[lin((1,f),(mu,g)) for mu in (LEFT,RIGHT)]
    knots=[0,200,1000,5000,20000]
    lower=[descent(row,0,20000) for row in p]
    signs=[''.join('+' if eval_at(row,k)>0 else '-' if eval_at(row,k)<0 else '0' for k in knots) for row in p]
    require(lower[0]==lower[1] and lower[0]['variations']==4 and signs==['+-+-+']*2,'lower ranks not certified')
    result=dict(lower=dict(knots=knots,signs=signs,descartes=lower))
    for key,a,b,pattern in [('middle',20000,60000,[(0,'++'),(1,'+-'),(1,'-+')]),
                             ('higher',60000,LIMIT,[(0,'++'),(0,'--'),(1,'+-')])]:
        result[key]=dict(left=a,right=b)
        for name,row,(n,ends) in zip('FGW',(f,g,w),pattern,strict=True):
            desc=descent(row,a,b)
            require(desc['variations']==n and (desc['signs'][0]+desc['signs'][-1])==ends,
                    'different pole or extremum structure')
            result[key][name]=desc
    require(eval_at(g,32000)<0 and eval_at(w,32000)<0,'pole may be after the minimum')
    require(eval_at(p[1],32000)>0 and eval_at(p[1],60000)>0 and eval_at(p[0],LIMIT)<0,
            'edge crossing not excluded')
    result['checks']={str(x):[str(eval_at(row,x)) for row in [f,g,w,*p]]
                       for x in (20000,32000,60000,LIMIT)}
    return result


def polynomial_interval(p,lo,hi):
    """Horner enclosure on a nonnegative rational interval."""
    require(0<=lo<=hi,'negative argument')
    left=right=Q(0)
    for a in reversed(p):
        left,right=(lo if left>=0 else hi)*left+a,(hi if right>=0 else lo)*right+a
    return left,right


def critical(f,g,w,bits=160):
    row=integers(w)
    a,b=32000,60000
    require(sign(row,a,0)<0<sign(row,b,0),'wrong orientation')
    scale=1<<bits
    a*=scale
    b*=scale
    while b-a>1:
        mid=(a+b)//2
        s=sign(row,mid,bits)
        if not s:
            a=b=mid
            break
        if s<0:
            a=mid
        else:
            b=mid
    z=Q(a,scale),Q(b,scale)
    p1,p2=polynomial_interval(f,*z)
    q1,q2=polynomial_interval(g,*z)
    require(p1>0 and q2<0,'local value not separated')
    mu=p1/(-q1),p2/(-q2)
    require(LEFT<mu[0]<=mu[1]<RIGHT and mu[1]-mu[0]<Q(1,10**20),'threshold interval too wide')
    # Record a compact outward rounding. Absolute decisions below always use exact endpoints.
    precision=10**30
    outer=[Q(int(mu[0]*precision),precision),Q(int(mu[1]*precision)+1,precision)]
    require(outer[1]-outer[0]<=Q(2,precision),'insufficient precision')
    return z,outer


def neighbors(pair,digits):
    scale=10**digits
    left=Q(int(pair[0]*scale),scale)
    right=left+Q(1,scale)
    require(left<pair[0] and pair[1]<right,'threshold may touch grid')
    return left,right


def branch(params,mu,f,g):
    poly=lin((1,f),(mu,g))
    roots=isolate(poly,len(poly)-1,bits=80,horizon=20)
    require(len(roots)>=5,'missing fifth positive root')
    model=normalize(params,mu)
    band.stability(model)
    trial=[]
    for n in (28,40,56):
        r=ritz.certify(ritz.assemble(model,n),5,radius='1e-14')
        trial.append(r)
        if r['certified']:
            break
    require(r['certified'],'weak form not enclosed')
    return dict(mu=str(mu),z=[[str(a),str(b)] for a,b in roots],
                frequencies=[[str(v) for v in bounds(pair,'lambda')] for pair in roots],
                trials=trial,continuous=[r['lo'],r['hi']])


def calculate(params):
    f,g,w=pieces(params)
    info=regions(f,g,w)
    z,mu=critical(f,g,w)
    lo,hi=neighbors(mu,12)
    a,b=(branch(params,m,f,g) for m in (lo,hi))
    require(len(a['z'])==5 and len(b['z'])==7 and Q(a['z'][4][0])>60000 and
            20000<Q(b['z'][4][0])<=Q(b['z'][5][1])<60000,'contradiction with rank proof')
    delta=Q(a['frequencies'][4][0])-Q(b['frequencies'][4][1])
    # M(lo) <= M(hi) <= (hi/lo)*M(lo); use 1−(1+x)^(-1/4) <= x/4.
    physical_bound=Q(a['continuous'][1])*(hi-lo)/(4*lo)
    low=Q(a['continuous'][0])-Q(b['continuous'][1])
    high=Q(a['continuous'][1])-Q(b['continuous'][0])
    require(low<=physical_bound and high>=0,'violation of monotonicity')
    return dict(proof=info,z=list(map(str,z)),mu=list(map(str,mu)),
               critical_lambda=list(map(str,bounds(z,'lambda'))),left=a,right=b,
               jump_lower=str(delta),continuum_change_upper=str(physical_bound),
               continuous_difference=list(map(str,(max(Q(0),low),min(physical_bound,high)))),
               F=list(map(str,f)),G=list(map(str,g)))
