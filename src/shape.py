"""Diagnose the published normalized wedge displacement without fitting an eigenvalue."""
import argparse
from fractions import Fraction as Q
from pathlib import Path
from uuid import uuid4
from .wedge import inputs,ROOT,TARGET,radius,show,plus,times,enclose,residual
from .taylor import Expansion,lin
from math import comb
from .isolation import isolate,verdict,distance,bounds
from .dispatch import now,read,write,digest
from .digitize import export_csv


def interval(s):
    return Q(s)-radius(s),Q(s)+radius(s)


def square(box):
    assert box[0]>0
    return box[0]**2,box[1]**2


def shifted(p,z):
    """Bound p about its midpoint to avoid dependency inflation."""
    c=sum(z)/2
    r=(z[1]-z[0])/2
    coeff=[sum(p[j]*comb(j,k)*c**(j-k) for j in range(k,len(p))) for k in range(len(p))]
    return enclose(coeff,(-r,r))


def coefficient_box(cols,z,c1):
    # At a fixed z, extrema with respect to the initial slope occur at endpoints.
    out=[]
    for a,b in zip(*cols,strict=True):
        ends=[shifted(lin((1,a),(s,b)),z) for s in c1]
        out.append((min(v[0] for v in ends),max(v[1] for v in ends)))
    return out


def internal(cols,ref,z,slope):
    vals=coefficient_box(cols,z,slope)
    status=[verdict(box,s,radius(s)) for box,s in zip(vals,ref,strict=True)]
    d=dict(no_overlap=[k for k,v in enumerate(status) if v=='difference'],
           contained=[k for k,v in enumerate(status) if v=='support'],
           undecided=[k for k,v in enumerate(status) if v=='unresolved'])
    d.update(z=list(map(str,z)),slope=list(map(str,slope)),bc_upper=residual(vals,z),
             boxes=[[show(v) for v in box] for box in vals])
    return d


def compatible_slope(cols,ref,z):
    # At fixed frequency each reported row is a linear strip in C1/C0.
    allowed=interval(ref[1])
    limiting=[1,1]
    for k,((a,b),s) in enumerate(zip(zip(*cols,strict=True),ref,strict=True)):
        u=enclose(a,(z,z))[0]
        v=enclose(b,(z,z))[0]
        x,y=interval(s)
        if not v:
            if not x<=u<=y:
                return None
            continue
        l,r=sorted(((x-u)/v,(y-u)/v))
        if l>allowed[0]:
            limiting[0]=k
        if r<allowed[1]:
            limiting[1]=k
        allowed=max(l,allowed[0]),min(r,allowed[1])
        if allowed[0]>allowed[1]:
            return None
    return dict(bounds=list(map(show,allowed)),active=limiting)


def printed_boundary(ref,omega):
    # Constant term normalized to exactly one, all other coefficients free inside display bins.
    coef=[(Q(1),Q(1))]+[interval(s) for s in ref[1:]]
    z=square(interval(omega))
    def dot(row):
        out=(Q(0),Q(0))
        for j,v in enumerate(coef):
            a=row(j)
            out=plus(out,times(v,(a,a)))
        return out
    m=dot(lambda j:j*(j-1)+100*j)
    shear=[dot(lambda j:j*(j-1)*(j-2)-Q(3,2)*j*(j-1)-2*j-100+Q(45,16)*v) for v in z]
    v=min(b[0] for b in shear),max(b[1] for b in shear)
    return dict(moment=list(map(show,m)),shear=list(map(show,v)),
                zero_possible=[a<=0<=b for a,b in (m,v)])


def scan(ref,omega26,omega27):
    model=Expansion(inputs())
    cols=model.columns(64)
    cases=list(model.determinants(cols))
    lookup={p:isolate(poly,1,bits=100) for p,poly,_ in cases}
    options={'n26':lookup[25][0],'n27':lookup[26][0],
             'printed26':(Q(omega26)**2,)*2,'printed27':(Q(omega27)**2,)*2,
             'window26':square(interval(omega26)),'window27':square(interval(omega27))}
    rows=[]
    for p,d,matrix in cases:
        tests=dict(options)
        if lookup[p]:
            tests['own']=lookup[p][0]
        for name,z in tests.items():
            for k,label in enumerate(('moment','shear')):
                a,b=enclose(matrix[k],z),enclose(matrix[k+2],z)
                if b[0]<=0<=b[1]:
                    lo,hi,err,result='','','','zero_denominator_possible'
                else:
                    r=times(a,(-1/b[0],-1/b[1]))
                    lo,hi=map(show,r)
                    err=show(distance(r,interval(ref[1]))[0])
                    result=verdict(r,ref[1],radius(ref[1]))
                rows.append(dict(p=p,omega_source=name,omega_mid=show(sum(bounds(z,'Omega'))/2),
                     row=label,lo=lo,hi=hi,separation_lower=err,verdict=result))
    plain=[a[:27] for a in cols]
    check={k:internal(plain,ref,z,interval(ref[1])) for k,z in options.items()}
    check['given_witness']=internal(plain,ref,options['printed26'],(Q('16.7677798'),)*2)
    return rows,check,{k:compatible_slope(plain,ref,z[0]) for k,z in options.items() if k.startswith('printed')}


def run(folder):
    origin=read(ROOT/TARGET)
    if digest(ROOT/TARGET)!='839942ddf9d79ead83d851f3451fd551b60f4e11a0303fcaa45180f589ef7cf2':
        raise ValueError('transcription changed')
    ref=origin['mode1_after_eq79']['coefficients']
    omega27=origin['eq77']['Omega'][0]
    omega26=origin['eq78']['Omega'][0]
    rows,tests,slopes=scan(ref,omega26,omega27)
    review=printed_boundary(ref,omega27)
    folder.mkdir(parents=True,exist_ok=False)
    export_csv(folder/'slope.csv',rows)
    closest=sorted((r for r in rows if r['separation_lower']),key=lambda r:Q(r['separation_lower']))[:5]
    stats={v:sum(r['verdict']==v for r in rows) for v in ('support','difference','unresolved','zero_denominator_possible')}
    summary=dict(at=now(),source=digest(__file__),protocol=digest(ROOT/'inputs/SHAPE.json'),printed=digest(ROOT/TARGET),
                 analysis='Post hoc display checks. A compatible internal series need not satisfy the supports.',
                 boundary=review,checks=tests,slopes=slopes,closest=closest,stats=stats,
                 table=digest(folder/'slope.csv'))
    write(folder/'summary.json',summary)
    print(folder,review,slopes,stats,closest[:1])
    print({k:v['no_overlap'] for k,v in tests.items()})


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--save',type=Path)
    a=p.parse_args()
    run(a.save or Path('runs/P01')/('shape-'+uuid4().hex[:10]))
