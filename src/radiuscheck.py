"""Independent weak-form verification of the six-decimal Fig. 4 radius brackets."""
import csv
from fractions import Fraction as F
from functools import lru_cache
from .inverse import pencil,base,source
from .ledger import require

SCALE=10**32
H=F(1,10**10)


def floor_triple(v,upper):
    """Bound the rounded 2 × 2 matrix in quadratic form order."""
    a,b,c=(x*SCALE//1 for x in v)
    d=2 if upper else -1
    return tuple(F(x,SCALE) for x in (a+d,b,c+d))


def condensed_curve(v):
    """(N0 + N1 R)/(D0+R) = b²/(a+R) − c, with body mass already included."""
    a,b,c=v
    require(a>0,'sign of divisor not established')
    return b*b-a*c,-c,a


def at(curve,x):
    a,b,c=curve
    return (a+b*x)/(c+x)


def cross(first,second,subtract=0):
    """Numerator of first(R) − second(R) − subtract; both denominators are positive."""
    a,b,c=first
    u,v,w=second
    return (a*w-u*c-subtract*c*w,a+b*w-u-v*c-subtract*(c+w),b-v-subtract)


def controls(poly,left,right):
    """Exact Bernstein coefficients. For an infinite end use powers of R−left."""
    a,b,c=poly
    y=a+left*(b+left*c)
    slope=b+2*left*c
    if right is None:
        return y,slope,c
    d=right-left
    return y,y+slope*d/2,y+d*(slope+c*d)


@lru_cache(None)
def pair(q,mass,j,cut):
    below,above=pencil(base(j,cut),q,mass)
    return condensed_curve(floor_triple(above,True)),condensed_curve(floor_triple(below,False))


def angle_curves(q,cut):
    """At the corner, use the response to a positive tension, not a differentiated series."""
    require(0<q<8,'outside energy coercivity estimate')
    lo,hi=pair(q,F(2),0,cut)
    plus_lo,plus_hi=pair(q,F(2),10*H,cut)
    return lo,hi,cross(lo,plus_hi,q*H/5),cross(hi,plus_lo,q*H*(1-H/8)/5)


def load_rows(path):
    chosen=source(path)
    with path.open(encoding='utf-8-sig',newline='') as f:
        by_index={(int(x['i']),int(x['j'])):F(x['lambda_plot']) for x in csv.DictReader(f) if x['figure']=='4'}
    return {(x['i'],x['j']):(F(x['lo']),by_index[x['i'],x['j']],F(x['hi'])) for x in chosen}


def calculate(rows,protocol,cut=16):
    def limit(i,j,rho,side):
        l,c,u=rows[i,j]
        x=c+F(rho)*((l if side=='L' else u)-c)
        return pair(x**4,F(i,50),j,cut)
    signs={}
    def sign(label,p,a,b,target):
        control=controls(p,a,b)
        require(all(v*target>0 for v in control),'uncertified polynomial '+label+' '+str(list(map(float,control))))
        signs[label]=dict(interval=[str(a),str(b) if b is not None else 'infinity'],sign=target,
                     coefficients=list(map(str,p)),controls=list(map(str,control)))
    def outside(label,rho,x,y,a,b):
        u=limit(*x,rho,'U')[1]
        l=limit(*y,rho,'L')[0]
        sign(label,cross(u,l),a,b,-1)
    # A relaxed common radius first bounds R,T, including all smaller radii.
    outside('R_le_4','.16',(100,0),(0,100),F(0),F(4))
    outside('R_ge_6','.16',(0,100),(100,0),F(6),None)
    require(at(limit(100,0,'.16','L')[0],6)>8 and at(limit(100,0,'.16','U')[1],4)<12,'T')
    one,two,three=protocol['targets']
    r=F(one['R'])
    outside('fit_left',one['lower'],(30,0),(80,100),F(4),r)
    outside('fit_right',one['lower'],(30,0),(80,10),r,F(6))
    upper=at(limit(30,0,two['lower'],'U')[1],F(5))
    require(upper<10,'cannot exclude fixed candidate')
    r=F(three['R'])
    outside('nonpositive_left',three['lower'],(40,0),(0,90),F(4),r)
    f,_,positive,_=angle_curves(F('5.26774457'),cut)
    high=limit(40,0,three['lower'],'U')[1]
    sign('nonpositive_right_F',cross(high,f),r,F(6),-1)
    sign('nonpositive_right_H',positive,r,F(6),1)
    cases=[]
    scores=[]
    for target in protocol['targets']:
        rho,r,t,q=(F(target[k]) for k in ('upper','R','T','q'))
        name,sgn=target['name'],target['sign']
        require(F(target['lower'])<rho<=F('.16') and 4<r<6 and 8<t<12,'bad witness')
        f,g,positive,negative=angle_curves(q,cut)
        fm=sgn*(at(f if sgn>0 else g,r)-t)
        require(fm>0,'corner sign of F')
        sign(name+'_witness_H',positive if sgn>0 else negative,r,r,sgn)
        margins=[]
        for i,j in rows:
            a=t-at(limit(i,j,rho,'L')[1],r)
            b=at(limit(i,j,rho,'U')[0],r)-t
            require(min(a,b)>0,'reading conflict '+str((name,i,j)))
            scores.append(dict(case=name,i=i,j=j,margin_L=str(a),margin_U=str(b)))
            margins.append(min(a,b))
        cases.append(dict(name=name,rho=str(rho),R=str(r),T=str(t),q=str(q),sign=sgn,F_margin=str(fm),
                  windows=len(margins),minimum_T_margin=str(min(margins)),approx=float(min(margins))))
    return dict(cut=cut,h=str(H),candidate_deficit=str(10-upper),certificates=signs,results=cases),scores
