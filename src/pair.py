"""Two-mode compatibility certificate for a common static support (Table 2, column 3)."""
from fractions import Fraction as F
from functools import lru_cache
from math import factorial,comb
from pathlib import Path
from collections import Counter
import argparse
import sys
from uuid import uuid4
from .dispatch import digest,now,read,write
from .enclosure import Interval as I
from .ledger import require
from . import replay_inputs

# Four uniform fundamental solutions and the two boundary operators at X=1.
@lru_cache(maxsize=None)
def columns(p):
    cols=[]
    for j in range(4):
        u=[F(0)]*((p-j)//4+2)
        v=u.copy()
        for i,k in enumerate(range(j,p+1,4)):
            f=F(1,factorial(k))
            u[i]+=f*k*(k-1)
            u[i+1]-=F(81,50)*f*k
            v[i]+=f*k*(k-1)*(k-2)
            v[i+1]+=2*f
        cols.append((u,v))
    return cols


def minors(p):
    c=columns(p)
    for i,j in [(0,1),(1,3),(0,2),(2,3)]:
        g=[F(0)]*(len(c[i][0])+len(c[j][0])-1)
        for r,row in enumerate(zip(*c[i])):
            for s,col in enumerate(zip(*c[j])):
                g[r+s]+=row[0]*col[1]-row[1]*col[0]
        yield i,j,g


def omitted(j,p,h):
    """Absolute componentwise tail for any extension beyond degree p."""
    k=(p-j)//4+1
    def series(der):
        n=4*k+j-der
        ratio=h*F(factorial(n),factorial(n+4))
        require(n>=0 and ratio<1,'tail not decreasing')
        return h**k/factorial(n)/(1-ratio)
    return series(2)+h*F(81,50)*series(1),series(3)+2*h*series(0)


def enclose(g,q):
    mid=(q.lo+q.hi)/2
    d=(q.hi-q.lo)/2
    c=[sum(g[k]*comb(k,j)*mid**(k-j) for k in range(j,len(g))) for j in range(len(g))]
    h=sum(abs(c[j])*d**j for j in range(1,len(c)))
    return I(c[0]-h,c[0]+h)


def row(p,q,scale,tail=False):
    if tail:
        errors=[omitted(j,p,q.hi) for j in range(4)]
        mag=[[sum(abs(c)*q.hi**k for k,c in enumerate(g)) for g in pair] for pair in columns(p)]
    result=[]
    for i,j,g in minors(p):
        v=enclose(g,q)
        if tail:
            err=sum(errors[i][k]*(mag[j][1-k]+errors[j][1-k])+mag[i][k]*errors[j][1-k]
                    for k in range(2))
            v+=I(-err,err)
        result.append(I(F(v.lo*scale//1,scale),-F(-v.hi*scale//1,scale)))
    return tuple(result)


def generate(rule):
    c=read(Path(__file__).resolve().parents[1]/'inputs/C2.json')
    group=c['rows'][2]
    require((group['mu'],group['gamma'],group['delta'])==(2,.9,0),'case mismatch')
    limit=F(str(c['atol']))
    require(c['rtol']==0,'window type')
    n=rule['last']
    for i in [1,2]:
        x=F(str(group['target'][i]))
        d=F(i-1,10**6)
        q=I(((x-limit)**2-d)**2,((x+limit)**2+d)**2)
        yield {p:row(p,q,10**rule['scale'],tail=p==n) for p in range(3,n+1)}


def on_box(row,t0,t1,r0,r1):
    a,b,c,d=row
    return tuple(a+t*b+r*c+t*r*d if t is not None and r is not None else
                 b+r*d if r is not None else c+t*d if t is not None else d
                 for t in (t0,t1) for r in (r0,r1))


def minors_signs(rows):
    def dd(a,b,c):
        return (a[0]*(b[1]*c[2]-b[2]*c[1])-a[1]*(b[0]*c[2]-b[2]*c[0])
                +a[2]*(b[0]*c[1]-b[1]*c[0]))
    matrix=tuple(zip(*rows))
    return [(-1)**j*dd(*[v for i,v in enumerate(matrix) if i!=j]).sign() for j in range(4)]

def sign(test):
    signs=set(x.sign() for x in test)
    return next(iter(signs)) if len(signs)==1 else 0


def exclude(rows):
    """Either a strict separating functional or incompatible nullspace signs."""
    f,g,prev=rows
    for scale in (2000,100000):
        margins=[scale*x+y for x,y in zip(f,g)]
        if sign(margins):
            return dict(method='linear',multiplier=scale,sign=sign(margins),
                        margins=[m.strings() for m in margins])
    cofactors=minors_signs((f,g,prev))
    require(-1 in cofactors and 1 in cofactors,'undecided cell')
    return dict(method='minors',alternating_signs=cofactors)


def proof(protocol):
    a,b=generate(protocol)
    n=protocol['last']
    left={i:sign(on_box(u,0,80,0,None)) for i,u in a.items() if i>=4}
    bottom={i:sign(on_box(u,0,None,0,10)) for i,u in a.items() if i>=4}
    require(all(left.values()) and all(bottom.values()),'unbounded lower cover')
    aa={i:on_box(u,80,None,10,None) for i,u in a.items() if i>=4}
    bb={i:on_box(u,80,None,10,None) for i,u in b.items()}
    try_second=[i for i,w in aa.items() if not sign(w)]
    try_third=[i for i in range(4,n+2) if not sign(bb[min(i,n)]) and not sign(bb[i-1])]
    cells=[]
    for i in try_second:
        for j in try_third:
            cells.append(dict(p_second=i,p_third=j,**exclude((aa[i],bb[min(j,n)],bb[j-1]))))
    return dict(application='Lower supports separated by second datum alone. Last row covers all larger degrees.',
                first_finite=4,last=n,left=left,bottom=bottom,
                second={i:[k.strings() for k in w] for i,w in aa.items()},
                third={i:[k.strings() for k in w] for i,w in bb.items()},
                try_second=try_second,try_third=try_third,cells=cells,
                summary=dict(pairs=(n-3)*(n-2),after_single=len(cells),
                             methods=dict(Counter(c['method'] for c in cells)),
                             multipliers=dict(Counter(c['multiplier'] for c in cells if c['method']=='linear'))))


def run(out):
    root=Path(__file__).resolve().parents[1]
    frozen=root/'inputs/C2_pair.json'
    name=frozen.relative_to(root).as_posix()
    rule=replay_inputs.load(root,'pair',name)[name]
    out.mkdir(exist_ok=False,parents=True)
    write(out/'order.json',dict(at=now(),argv=[sys.executable,*sys.orig_argv[1:]],protocol=digest(frozen),replay=replay_inputs.MANIFESTS['pair'],
          source={k:digest(root/k) for k in ['src/pair.py','src/enclosure.py','src/replay_inputs.py']}))
    p=proof(rule)
    write(out/'certificate.json',p)
    write(out/'summary.json',dict(at=now(),**p['summary'],hashes={k:digest(out/k)
          for k in ['order.json','certificate.json']}))
    print(out,p['summary'])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--save',type=Path,default=Path('runs')/('pair-'+uuid4().hex[:10]))
    run(parser.parse_args().save)
