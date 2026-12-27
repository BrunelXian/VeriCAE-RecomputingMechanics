"""Separate a genuine low-order spectral collision from a continuous beam mode."""
from fractions import Fraction as Q
from .display import confirmed,scaled
from .isolation import integers,distance
from .ledger import require
from .ordercheck import unpack
from .probe_lag import printed
from .taylor import prod,lin,Expansion


def value(poly,x):
    v=Q(0)
    for a in reversed(poly):
        v=v*x+a
    return v


def cubic():
    """Coefficients in z, each a polynomial in mu, at gamma=0."""
    return ((Q(1),),(-Q(1,12),-Q(1,3)),(Q(1,2880),Q(1,630)),(Q(0),-Q(1,302400)))


def discriminant():
    d,c,b,a=cubic()
    require(d==(Q(1),),'expected constant term one')
    m=prod
    return lin((1,m(m(b,b),m(c,c))),(-4,m(a,m(m(c,c),c))),(-4,m(b,m(b,b))),
               (-27,m(a,a)),(18,m(a,m(b,c))))


def critical(interval,places):
    """A single sign change gives at most one positive zero, and opposite signs prove existence."""
    poly=integers(discriminant())
    require(list(poly)==[1715,15680,10864,-229120,-537600],'lost sign certificate')
    left,right=map(Q,interval)
    require(0<left<right and value(poly,left)>0>value(poly,right),'critical point not bracketed')
    scale=10**places
    for _ in range(8*places+200):
        if int(left*scale)==int(right*scale):
            return scaled(int(left*scale),places),scaled(int(right*scale)+1,places)
        x=(left+right)/2
        v=value(poly,x)
        require(v!=0,'exact collision encountered')
        if v>0:
            left=x
        else:
            right=x
    raise ArithmeticError('not enough precision to determine neighbours')


def inspect(raw):
    mu=Q(raw['input']['mu'])
    exp=Expansion(raw['scan']['model']['params'])
    step,coefs,_=list(exp.determinants(exp.columns(7)))[-1]
    require(step==7 and coefs==tuple(value(c,mu) for c in cubic()),'series and analytic cubic disagree')
    disc=value(discriminant(),mu)
    # All coefficients of P(-z) positive. Thus all real roots are strictly positive.
    require(disc!=0 and all((-1)**i*x>0 for i,x in enumerate(coefs)),'cannot count positive roots')
    n=3 if disc>0 else 1
    entries=[unpack(raw['scan'],rank).get(7) for rank in range(1,6)]
    require([r is not None for r in entries]==[i<n for i in range(5)],'unresolved count')
    roots=[r['value'] for r in entries if r]
    assert len(roots)==n
    gap=distance(roots[1],roots[2]) if n==3 else None
    require(not gap or gap[0]>0,'observed intervals intersect')
    weak=[(Q(r['lo']),Q(r['hi'])) for r in raw['weak']['trials'][-1]['roots']]
    require(len(weak)==5 and all(x[1]<y[0] for x,y in zip(weak,weak[1:])),'continuous modes not separated')
    res=dict(label=raw['input']['label'],mu=str(raw['input']['mu']),disc=str(disc),count=n,
        first=confirmed(roots[0]),second=confirmed(roots[1]) if gap else '',third=confirmed(roots[2]) if gap else '',
        gap=confirmed(gap),gap_lo=str(gap[0]) if gap else '',gap_hi=str(gap[1]) if gap else '',
        same_six=printed(roots[1])==printed(roots[2]) if gap else None,
        weak2=confirmed(weak[1]),weak3=confirmed(weak[2]),weak_gap=confirmed(distance(weak[1],weak[2])))
    return res,weak


def contrast(left,right,places,weak):
    changes=[]
    require(len(left)==len(right)==60,'unexpected decision coverage')
    for a,b in zip(left,right,strict=True):
        key={k:a[k] for k in ('mode','epsilon','rule')}
        require(all(b[k]==v for k,v in key.items()),'different decision keys')
        before,after=a['output_p'],b['output_p']
        if before!=after or a['printed']!=b['printed'] or a['within']!=b['within']:
            changes.append(dict(digits=places,**key,before=before,after=after,
                   before_print=a['printed'],after_print=b['printed'],prior=a['within'],current=b['within']))
    span=max(distance(x,y)[1] for x,y in zip(*weak,strict=True))
    return dict(digits=places,changes=changes,max_continuous_shift_upper=str(span))
