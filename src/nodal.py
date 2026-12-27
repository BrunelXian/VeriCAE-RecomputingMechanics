"""Conditional Fig. 6. Certify a common fundamental mode for all rotational supports.

For a given z below the first clamped-left pole, eliminate all but the left
displacement/slope in the pencil K-zM. Variational bounds are retained after
minimization in the eliminated variables. The off-diagonal entry is bounded
by polarization, not by entrywise comparison of a Loewner lower/upper pair.
"""
import argparse
import csv
from decimal import Decimal as D,localcontext
from fractions import Fraction as F
from pathlib import Path
import sys
import time
from . import ritz
from .dispatch import digest,read,write,now
from .newedge import axes,params
from .digitize import export_csv

ROOT=Path(__file__).resolve().parents[1]
KEYS=('6A','6B')


def model(key):
    case=params(key,0,0)
    case['left']=[0,0]
    return case


def condensed(a,band):
    """Symmetric elimination from the last row to row 2. Reject non-positive pivots."""
    for i in reversed(range(2,len(a))):
        piv=a[i][i]
        if piv<=0:
            raise ArithmeticError('lost positive definiteness in the clamped subspace')
        start=max(0,i-band)
        for r in range(start,i):
            if a[i][r]:
                q=a[i][r]/piv
                for j in range(start,r+1):
                    if a[i][j]:
                        a[r][j]-=q*a[i][j]
    return a[0][0],a[1][0],a[1][1]


def matrix(s,z,lower):
    k,m,n,b=s['K'],s['m'],s['n'],s['bw']
    if s['free']!=4 or z<0 or s['Smin']<0:
        raise ValueError('positive tension, two unrestrained trace pairs required')
    a=[[k[i][j]-z*s['M'][i][j] for j in range(i+1)] for i in range(m)]
    if lower:
        # As in ritz._inertia, incomplete bending squares are dropped. Bound
        # pure mass on the tail and minimize its six cross-coupling squares.
        mu=s['Imin']-z*s['Amax']/((2*n-1)*(2*n-3))**2
        if mu<=0:
            raise ArithmeticError('tail coercivity not certified')
        for i,row in enumerate(s['remainder'],m-4):
            for j,x in enumerate(row,m-4):
                a[i][j]-=x
        for t in range(ritz.TAIL):
            i=m+t
            g={j:k[i][j]-z*s['M'][i][j]-s['bend'][i][j] for j in range(m-ritz.TAIL,m)}
            for j in g:
                for l in range(m-ritz.TAIL,j+1):
                    a[j][l]-=(2*(n+t)+1)*g[j]*g[l]/mu
    return condensed(a,max(b,ritz.TAIL-1))


def bound(s,value):
    """Interval enclosure of each entry in D at one lambda."""
    z=F(value)**4
    low=matrix(s,z,True)
    high=matrix(s,z,False)
    a,b,c=map(lambda x,y:x-y,high,low)
    if min(a,c)<0 or b*b>a*c:
        raise ArithmeticError('inconsistent form bounds')
    def quadratic(d,sign):
        return d[0]+sign*2*d[1]+d[2]
    cross=((quadratic(low,1)-quadratic(high,-1))/4,(quadratic(high,1)-quadratic(low,-1))/4)
    return (low[0],high[0]),cross,(low[2],high[2])


def proposal(p,cut=24):
    """Decimal Ritz values locate a candidate only. A certificate need not trust them."""
    s=ritz.assemble(p,cut)
    clamp=ritz.assemble(dict(p,left=['fixed','fixed']),cut)
    with localcontext() as ctx:
        ctx.prec=52
        m=s['m']
        km=[[(ritz.dec(x),ritz.dec(y)) for x,y in zip(s['K'][i],s['M'][i])] for i in range(m)]
        def cross(x):
            z=x**4
            return condensed([[k-z*h for k,h in row] for row in km],s['bw'])[1]
        lo,hi=D(0),ritz.estimate(clamp,1)*D('0.999999999')
        if not cross(lo)>0>cross(hi):
            raise ArithmeticError('no Ritz bracket for D12')
        for _ in range(90):
            mid=(lo+hi)/2
            if cross(mid)>0:
                lo=mid
            else:
                hi=mid
        return mid.quantize(D('1e-14'))


def outward(pair,digits=19):
    scale=10**digits
    lo,hi=pair
    def fmt(v):
        return ('-' if v<0 else '')+str(abs(v)//scale)+'.'+str(abs(v)%scale).zfill(digits)
    return [fmt(lo*scale//1),fmt(-(-hi*scale//1))]


def certify(s,candidate,radius=D('1e-13')):
    lo,hi=candidate-radius,candidate+radius
    if not 0<lo<hi or hi-lo>D('2e-12'):
        raise ValueError('invalid or too wide frequency window')
    left,right=bound(s,lo),bound(s,hi)
    if not left[1][0]>0>right[1][1]:
        raise ArithmeticError('off-diagonal sign not separated')
    if not all(d[0][1]<0<d[2][0] for d in (left,right)):
        raise ArithmeticError('unresolved sign of diagonal entries')
    tl,tu=-left[0][1],-right[0][0]
    if not F(1,10000)<tl<=tu<10**7 or tu-tl>=F(1,10**8):
        raise ArithmeticError('outside T range or interval too wide')
    def entries(d):
        return {k:outward(v) for k,v in zip(('D11','D12','D22'),d)}
    interval=outward((tl,tu))
    return dict(cut=s['n'],lambda_interval=[str(lo),str(hi)],T_interval=interval,
                omega_squared=outward((F(lo)**4,F(hi)**4)),at_lo=entries(left),at_hi=entries(right),
                discrete_overlap=[j for j in range(111) if F(interval[0])<=F(axes(0,j)[1])<=F(interval[1])])


def certificate(key):
    p=model(key)
    center=proposal(p)
    failures=[]
    for n in (24,32,40):
        try:
            result=certify(ritz.assemble(p,n),center)
        except ArithmeticError as e:
            failures.append(dict(cut=n,error=str(e)))
        else:
            return dict(key=key,model=p,proposal=str(center),failures=failures,**result)
    raise ArithmeticError(failures)


def origin(key,i,j):
    return params(key,i,j)


def confirm(key,i,j,digits):
    p=origin(key,i,j)
    for n in (24,32,40):
        s=ritz.assemble(p,n)
        if '-' in ritz.signature(s,0,lower=True):
            raise ArithmeticError('nonpositive fundamental mode')
        # estimate() is accurate to 1e-19. Locate more tightly when requested.
        x=ritz.estimate(s,1)
        eps=D(10)**(-digits)
        if digits>=19:
            with localcontext() as ctx:
                ctx.prec=45
                lo,hi=x-D('2e-19'),x+D('2e-19')
                for _ in range(16):
                    q=(lo+hi)/2
                    if '-' in ritz.signature(s,q):
                        hi=q
                    else:
                        lo=q
                x=q
        candidate=ritz.certify(s,1,guess=x,radius=str(eps))
        if candidate['certified']:
            return candidate
    raise ArithmeticError('refined certificate not obtained')


def revisit(folder):
    pre=read(folder/'summary.json')
    if not pre['corrected'] or pre['factor'] not in (5,10):
        raise ValueError('expected 5x or 10x on corrected axes')
    path=folder/'vertices.csv'
    if digest(path)!=pre['hashes'][path.name]:
        raise ValueError('grid table changed')
    step=10//pre['factor']
    vertices={}
    with path.open(encoding='utf-8-sig',newline='') as f:
        for t in csv.DictReader(f):
            if (k:=t['profile']) in KEYS:
                i,j=int(t['i']),int(t['j'])
                if (k,i,j) in vertices or (t['x'],t['y'])!=axes(i,j):
                    raise ValueError('grid labels')
                vertices[k,i,j]=D(t['lambda_lo']),D(t['lambda_hi'])
    cache={}
    refined=[]
    for (k,i,j),(a,b) in vertices.items():
        if i+step>110:
            continue
        c,d=vertices[k,i+step,j]
        if a>d or c>b:
            continue
        for digits in (15,20):
            for ii in (i,i+step):
                if (k,ii,j,digits) not in cache:
                    value=confirm(k,ii,j,digits)
                    u,v=vertices[k,ii,j]
                    if v<D(value['lo']) or u>D(value['hi']):
                        raise ValueError('refinements disagree')
                    cache[k,ii,j,digits]=value
            high=cache[k,i,j,digits]
            low=cache[k,i+step,j,digits]
            diff=(D(high['lo'])-D(low['hi']),D(high['hi'])-D(low['lo']))
            if diff[0]>0 or diff[1]<0:
                break
        refined.append(dict(key=k,i=i,j=j,i_end=i+step,T=axes(i,j)[1],R_hi=axes(i,j)[0],
             R_lo=axes(i+step,j)[0],digits=digits,change_lo=str(diff[0]),change_hi=str(diff[1]),
             sign='+' if diff[0]>0 else '-' if diff[1]<0 else '?'))
    return dict(source=digest(path),factor=pre['factor'],vertices=[dict(key=k,i=i,j=j,digits=d,certificate=v)
         for (k,i,j,d),v in cache.items()],edges=refined)


def main(folder,grids):
    start=now()
    cpu=time.process_time()
    folder.mkdir(parents=True,exist_ok=False)
    files=['nodal','ritz','cases','surface','newedge','digitize','dispatch']
    write(folder/'order.json',dict(start=start,protocol=read(ROOT/'inputs/NODE.json'),
      source={f+'.py':digest(ROOT/'src'/(f+'.py')) for f in files},argv=[sys.executable,*sys.orig_argv[1:]],
      exposure='协议冻结后、编程前收到独立执行者的两组数值预报。求解器从夹持谱自动提议窗口，证书不使用该预报。'))
    rows=[]
    for k in KEYS:
        row=certificate(k)
        rows.append(row)
        print(k,row['T_interval'],row['lambda_interval'],row['cut'],row['discrete_overlap'],flush=True)
        write(folder/(k+'.json'),row)
    parts=[]
    for grid in grids:
        q=revisit(grid)
        parts.append(dict(grid=grid.as_posix(),source=q['source'],vertices=len(q['vertices']),edges=len(q['edges'])))
        print(q['factor'],len(q['edges']),sum(x['sign']=='+' for x in q['edges']))
        name='level'+str(q['factor'])
        write(folder/(name+'.json'),q)
        export_csv(folder/(name+'.csv'),q['edges'])
    write(folder/'summary.json',dict(start=start,end=now(),cpu=time.process_time()-cpu,exit_code=0,
          cases=rows,rechecked=parts,hashes={f.name:digest(f) for f in folder.iterdir()}))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--save',dest='folder',type=Path,required=True)
    p.add_argument('--grid',dest='grids',type=Path,action='append',default=[])
    main(**vars(p.parse_args()))
