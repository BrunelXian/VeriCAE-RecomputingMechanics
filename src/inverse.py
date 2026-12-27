"""Global set identification for Figure 4, conditional on the reading intervals.

D(z) is the 2x2 dynamic stiffness in retained coordinates (left slope,
right displacement). For each measured first-root window [l,u] use
K-l^4 M >= 0 and K-u^4 M not positive definite. The eliminated block is
proven positive. Loewner lower/upper bounds give necessary and sufficient
tests. Scalar epigraphs decrease in R. A dyadic partition of the compactified
R axis encloses the whole feasible set, including disconnected components.
"""
import argparse
import csv
import sys
import time
from fractions import Fraction as F
from pathlib import Path
from functools import lru_cache
from .dispatch import now,digest,write,read
from .digitize import export_csv
from .nodal import condensed,outward
from . import ritz
from .cases import model

N=10**14
ROOT=Path(__file__).resolve().parents[1]


def source(path):
    ref=read(path.parent/'calibration.json')
    if digest(path)!=ref['points'] or not all(s['frame_check'] for s in ref['stats']):
        raise ValueError('plot input not verified')
    with path.open('r',encoding='utf-8-sig',newline='') as f:
        rows=[dict(i=int(r['i']),j=int(r['j']),lo=r['lo_plot'],hi=r['hi_plot'])
              for r in csv.DictReader(f) if r['figure']=='4']
    rows.sort(key=lambda r:(r['i'],r['j']))
    if [(r['i'],r['j']) for r in rows]!=[(i,j) for i in range(0,101,10) for j in range(0,101,10)]:
        raise ValueError('unexpected grid')
    return rows


def case(i,j,r=0,t=0):
    return model(left=['fixed',r],right=[t,0],S=str(F(j,10)),bodyR=[str(F(i,50)),0,0])


@lru_cache(maxsize=16)
def base(j,n):
    return ritz.assemble(case(0,j),n)


def pencil(s,z,body):
    """Uniform beam. The omitted tail has diagonal bending and positive tension."""
    m,n,b=s['m'],s['n'],s['bw']
    if s['free']!=3 or s['remainder'] or s['Imin']!=1 or s['Smin']<0 or s['Amax']!=1:
        raise ValueError('uniform positive-tension setup required')
    k=s['K']
    mat=[[k[i][j]-z*s['M'][i][j] for j in range(i+1)] for i in range(m)]
    # First three retained coordinates correspond to y'(0), y(1), y'(1).
    mat[1][1]-=z*body
    above=condensed([row.copy() for row in mat],b)
    mu=1-z/((2*n-1)*(2*n-3))**2
    if mu<=0:
        raise ArithmeticError('tail may be nonpositive')
    for i in range(m,m+ritz.TAIL):
        coef=(2*(n+i-m)+1)/mu
        c=[k[i][j]-z*s['M'][i][j] for j in range(m)]
        for j,x in enumerate(c):
            if x:
                for l in range(j+1):
                    if c[l]:
                        mat[j][l]-=coef*x*c[l]
    below=condensed(mat,max(ritz.TAIL-1,b))
    a,b,c=(u-v for u,v in zip(above,below))
    if min(a,c)<0 or a*c<b**2:
        raise ArithmeticError('inconsistent dynamic stiffness')
    return below,above


def encode(triple,upper):
    """Round entries to a common integer scale, widening the diagonal in form order."""
    a,b,c=(q*N//1 for q in triple)
    margin=2 if upper else -1
    return (a+margin,b,c+margin)


def block(row):
    attempts=[]
    for n in (16,24,32):
        try:
            values=dict(row,cut=n)
            for label in ('lo','hi'):
                z=F(row[label])**4
                small,large=pencil(base(row['j'],n),z,F(row['i'],50))
                values[label+'_lower']=encode(small,False)
                values[label+'_upper']=encode(large,True)
            values['prior_errors']=attempts
            return values
        except ArithmeticError as exc:
            attempts.append([n,str(exc)])
    raise ArithmeticError(attempts)


def limit(x,blocks,lower):
    """Return the active bound on y=T/(10+T), clipped or sentinelled on [0,1]."""
    u=x.numerator
    v=x.denominator-u
    best,den,index=(0,1,None) if lower else (1,1,None)
    for k,(a,b,c) in enumerate(blocks):
        d=a*v+5*N*u
        if d<0 or d==0 and b:
            if lower:
                return F(2),k  # PSD impossible even at arbitrarily large finite T
            continue            # non-PD automatic
        if d==0:
            if not lower:
                continue
            p,q=-c,N
        else:
            p,q=b*b*v-c*d,N*d
        if p<0:
            if not lower:
                return F(-1),k
            continue
        s=p+10*q
        test=p*den-best*s
        if (test>0 if lower else test<0):
            best,den,index=p,s,k
    return F(best,den),index


def bounds(sets):
    outer_low=[r['lo_upper'] for r in sets]
    outer_high=[r['hi_lower'] for r in sets]
    inner_low=[r['lo_lower'] for r in sets]
    inner_high=[r['hi_upper'] for r in sets]
    @lru_cache(maxsize=None)
    def at(x):
        if not 0<=x<=1:
            raise ValueError('compact R outside [0,1]')
        return limit(x,outer_low,True),limit(x,outer_high,False),limit(x,inner_low,True),limit(x,inner_high,False)
    return at


def physical(x,m):
    if x==1:
        return None
    if not 0<=x<1:
        raise ValueError('out of range')
    return m*x/(1-x)


def compact(r,m):
    return F(r)/(m+F(r))


def project(box):
    return [physical(x,m) for x,m in zip(box,(5,5,10,10))]


def endpoints(box,outer):
    def display(x,i):
        if x is None:
            return 'unbounded'
        return outward((x,x),10)[i%2 if outer else 1-i%2]
    return {k:display(x,i) for i,(k,x) in enumerate(zip(('R_min','R_max','T_min','T_max'),box))}


def band(at,left,right):
    a,b=at(left),at(right)
    return b[0],a[1],a[2],b[3]


def rectangle(at):
    for q in [F(1,2**i) for i in range(0,28)]:
        a,b=compact(5-q,5),compact(5+q,5)
        (_, _),(_, _),(m,_),(n,_)=band(at,a,b)
        if m<=compact(10-q,10) and n>=compact(10+q,10):
            return q
    raise ArithmeticError('no certified rectangle about the caption candidate')


def enclose(sets,first=12,last=21):
    at=bounds(sets)
    leaves=[]
    possible=[]
    inner=[]
    areas=[F(0),F(0)]
    def search(level,k):
        left,right=F(k,2**level),F(k+1,2**level)
        (a,ia),(b,ib),(c,ic),(d,id_)=band(at,left,right)
        if a>b:
            tag='outside'
        elif level<first or level<last and c>d:
            search(level+1,2*k)
            search(level+1,2*k+1)
            return
        else:
            tag='partial' if c>d else 'inside strip'
            possible.append((left,right,a,b))
            areas[1]+=(right-left)*(b-a)
            if c<=d:
                areas[0]+=(right-left)*(d-c)
            for x in (left,right):
                if x==1:
                    continue
                low,high=at(x)[2][0],at(x)[3][0]
                if low<=high and low<1:
                    inner.append((x,x,low,high))
        leaves.append(dict(level=level,k=k,tag=tag,possible_y_low=str(a),possible_y_high=str(b),
                 certain_y_low=str(c),certain_y_high=str(d),outer_low_idx=ia,outer_high_idx=ib,
                 inner_low_idx=ic,inner_high_idx=id_))
    search(0,0)
    def extrema(rows):
        if not rows:
            raise ArithmeticError('no region found')
        return project([(min if i%2==0 else max)(p[i] for p in rows) for i in range(4)])
    outer=extrema(possible)
    witness=extrema(inner)
    if not sum(F(1,2**p['level']) for p in leaves)==1:
        raise ArithmeticError('partition coverage')
    widths=[abs(a-b) if a is not None and b is not None else None for a,b in zip(outer,witness)]
    q=rectangle(at)
    return dict(rows=len(sets),first=first,last=last,pieces=len(leaves),retained=len(possible),
        outer=endpoints(outer,True),attained_or_exceeded=endpoints(witness,False),
        endpoint_gaps=[outward((t,t),12)[1] if t is not None else None for t in widths],
        target=all(t is not None and t<=F(1,1000) for t in widths),
        guaranteed_absolute_half_width=str(q),compact_area=outward(areas,12)),leaves


def direct_check(rows,q):
    """Independent assembly order for the two stiffness corners of a sufficient box."""
    out=[]
    for r in rows:
        p=case(r['i'],r['j'])
        for sign,field in [(-1,'lo'),(1,'hi')]:
            left=str(5+sign*q)
            right=str(10+sign*q)
            mat=ritz.assemble(dict(p,left=['fixed',left],right=[right,0]),16)
            proof=ritz.signature(mat,F(r[field]),lower=sign<0)
            if (sign<0 and '-' in proof) or (sign>0 and '-' not in proof):
                raise ArithmeticError('corner check failed')
            out.append(dict(i=r['i'],j=r['j'],R=left,T=right,endpoint=field,
                            frequency=r[field],inertia=proof))
    return out


def main(dest,grid):
    start=now()
    cpu=time.process_time()
    dest.mkdir(parents=True,exist_ok=False)
    write(dest/'order.json',dict(at=start,protocol=read(ROOT/'inputs/INV.json'),
          input_hash=digest(grid),argv=[sys.executable,*sys.orig_argv[1:]],
          source={key+'.py':digest(ROOT/'src'/(key+'.py')) for key in
                   ('inverse','cases','ritz','dispatch','digitize','nodal')}))
    rows=source(grid)
    blocks=[block(row) for row in rows]
    write(dest/'blocks.json',dict(scale=N,reference='index from 0, triples D11,D12,D22',rows=blocks))
    cases={}
    for key,scope in [('all',blocks),('corners',[b for b in blocks if b['i']%100==b['j']%100==0])]:
        summary,slabs=enclose(scope)
        cases[key]=summary
        print(key,summary,flush=True)
        export_csv(dest/(key+'.csv'),slabs)
    checks=direct_check(rows,F(cases['all']['guaranteed_absolute_half_width']))
    export_csv(dest/'direct.csv',checks)
    write(dest/'summary.json',dict(start=start,end=now(),cpu=time.process_time()-cpu,exit_code=0,
        cases=cases,checks=len(checks),hashes={f.name:digest(f) for f in dest.iterdir()}))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--save',type=Path,required=True)
    p.add_argument('--grid',type=Path,default=ROOT/'runs/P01/figures/reading01/grid.csv')
    a=p.parse_args()
    main(a.save,a.grid)
