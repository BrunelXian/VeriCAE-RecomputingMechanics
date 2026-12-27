"""Table 5: certify a local interval of common finite constraint stiffness.

The truncated determinant is quadratic in K for nominally clamped
translation and rotation. We enclose its ordered positive roots over real
parameter intervals using three Bernstein control polynomials, each solved
by integer Descartes subdivision. This is a conditional, retrospective fit.
"""
import argparse
import csv
import hashlib
import math
from fractions import Fraction as Q
from pathlib import Path
import sys
import time
from uuid import uuid4
from .taylor import Expansion,lin,trim
from .isolation import isolate,bounds,distance,verdict
from .degree import models,name,HORIZON
from .tabledata import ROOT
from .joint import select
from .dispatch import read,write,digest,now
from .study import Hatchery,step,response,record

BASE=10**9
DELTA=10**7
LAST=54
BITS=64
DEN=1<<BITS
EPS=Q(1,10**6)


def rational_group(model,k):
    expansion=Expansion(dict(model['params'],left=[k,k]))
    return {n:p for n,p,_ in expansion.determinants(expansion.columns(LAST))}


def quadratic(model,expected):
    """Return aligned integer arrays A,B,C such that P(K)=A K²+B K+C, up to positive scale."""
    zero=rational_group(model,0)
    plus=rational_group(model,1)
    minus=rational_group(model,-1)
    results={}
    for p,c in zero.items():
        a=lin((Q(1,2),plus[p]),(Q(1,2),minus[p]),(-1,c))
        b=lin((Q(1,2),plus[p]),(Q(-1,2),minus[p]))
        center=lin((BASE**2,a),(BASE,b),(1,c))
        sha=hashlib.sha256(','.join(map(str,center)).encode('ascii')).hexdigest()
        if sha!=expected[p]:
            raise ValueError('central coefficient mismatch at p='+str(p))
        power=max(map(len,(a,b,c)))
        d=math.lcm(*(v.denominator for part in (a,b,c) for v in part))
        results[p]=tuple(tuple(int(v*d) for v in part)+(0,)*(power-len(part)) for part in (a,b,c))
    return results


def evaluate(poly,x):
    """Integer proportional to P(x); all entries of a family must be equally padded."""
    num=x.numerator
    den=x.denominator
    a=poly[-1]
    power=den
    for c in reversed(poly[:-1]):
        a=num*a+power*c
        power*=den
    return a


def controls(abc,l,r):
    if l>r:
        raise ValueError('reversed interval')
    return [tuple(a*2*u*v+b*(u+v)+2*c for a,b,c in zip(*abc))
              for u,v in ((l,l),(l,r),(r,r))]


def targets_for(g,rows,abc):
    tests=[]
    for row in rows:
        i,p=int(row['rank']),int(row['p'])
        value=Q(row['printed'])
        for side in (-1,1):
            x=(value+side*EPS/2)**2
            a,b,c=(evaluate(poly,x) for poly in abc[p])
            q=a*BASE*BASE+b*BASE+c
            if not q:
                raise ArithmeticError('exact threshold at center')
            sign=1 if q>0 else -1
            tests.append(dict(group=g,mode=i,p=p,side=side,ref=row['printed'],
                  poly=[a*sign,b*sign,c*sign],sign=sign))
    return tests


def safe(t,l,r):
    a,b,c=t['poly']
    return all(2*a*x*y+b*(x+y)+2*c>0 for x,y in ((l,l),(l,r),(r,r)))


def end(tests,direction):
    """Local component only. Probe outward until a sign changes at a printed endpoint."""
    def sample(m):
        return BASE+direction*m
    def failed(m):
        a,b=sorted([BASE,sample(m)])
        return [t for t in tests if not safe(t,a,b)]
    lo,hi=0,DELTA
    if not failed(hi):
        return sample(hi),[]
    while hi-lo>1:
        mid=(hi+lo)//2
        if failed(mid):
            hi=mid
        else:
            lo=mid
    excluded=[]
    for t in failed(hi):
        a,b,c=t['poly']
        k=sample(hi)
        if not a*k*k+b*k+c<0:
            raise ArithmeticError('interior reversal cannot be localized')
        excluded.append(dict(group=t['group'],mode=t['mode'],p=t['p'],K=k,side=t['side']))
    return sample(lo),excluded


def sign(x):
    return (x>0)-(x<0)


def derivative_sign(poly,low,high):
    """Outward Horner bounds on positive [low, high] / DEN, exact integers."""
    a=b=(len(poly)-1)*poly[-1]
    for j in range(len(poly)-2,0,-1):
        t=(j*poly[j])<<(BITS*(len(poly)-1-j))
        a=a*(low if a>=0 else high)+t
        b=b*(high if b>=0 else low)+t
    return sign(a) if sign(a)==sign(b) else 0


def enclose(abc,l,r,modes=5):
    block=controls(abc,l,r)
    if not block[0][0] or any(sign(p[0])!=sign(block[0][0]) for p in block):
        raise ArithmeticError('sign at low endpoint')
    groups=[isolate(p,modes+1,bits=BITS,horizon=HORIZON) for p in block]
    n=min(modes,len(groups[0]))
    if any(min(modes,len(roots))!=n for roots in groups):
        raise ArithmeticError('change in number of roots')
    expected=sign(block[0][0])
    previous=0
    packed=[]
    for i in range(n):
        low=min(int(roots[i][0]*DEN) for roots in groups)-1
        high=max(int(roots[i][1]*DEN) for roots in groups)+1
        if low<=previous or high>=(DEN<<HORIZON):
            raise ArithmeticError('root separation')
        if any(len(roots)>i+1 and roots[i+1][0]*DEN<=high for roots in groups):
            raise ArithmeticError('intruding root')
        expected=-expected
        if any(derivative_sign(p,low,high)!=expected for p in block):
            raise ArithmeticError('uncertain derivative at mode '+str(i+1))
        # Controls have the same signs outside, derivatives of one sign inside.
        packed.append([low,high])
        previous=high
    return packed


def check_stops(abc,l,r,rows):
    data=[]
    before={}
    sure=[set() for _ in range(5)]
    possible=[set() for _ in range(5)]
    for p in range(3,LAST+1):
        try:
            raw=enclose(abc[p],l,r)
        except ArithmeticError as exc:
            raise ArithmeticError(f'p={p} {exc}') from exc
        data.append([p,raw])
        current={}
        for i,(a,b) in enumerate(raw):
            current[i]=bounds((Q(a,DEN),Q(b,DEN)),'Omega')
            if i in before:
                minimum,maximum=distance(current[i],before[i])
                if maximum<=EPS:
                    sure[i].add(p)
                if minimum<=EPS:
                    possible[i].add(p)
        before=current
    hits=[]
    for row in rows:
        i=int(row['rank'])-1
        p=int(row['p'])
        rule='return_first_of_three'
        c=select(sure[i],set(),LAST)[rule]
        early=select(possible[i],set(),LAST)[rule]
        if early!=p or c!=p:
            raise ArithmeticError(f'stopping {i+1}: {early}..{c}, want {p}')
        interval=bounds(tuple(Q(z,DEN) for z in data[p-3][1][i]),'Omega')
        if verdict(interval,row['printed'])!='support':
            raise ArithmeticError(f'print at {p} mode {i+1}')
        hits.append(dict(mode=i+1,p=p,printed=row['printed'],lo=str(interval[0]),hi=str(interval[1])))
    return dict(l=l,r=r,certified=hits,series=data)


def point(abc,k,rows):
    """Fresh single-value comparison. Re-evaluate the chosen stopping rule from p=3."""
    prev={}
    levels=[{} for _ in range(5)]
    small=[set() for _ in range(5)]
    for p in range(3,LAST+1):
        poly=controls(abc[p],k,k)[0]
        roots=isolate(poly,5,bits=BITS,horizon=HORIZON)
        current={}
        for i,pair in enumerate(roots):
            levels[i][p]=current[i]=bounds(pair,'Omega')
            if i in prev:
                a,b=distance(current[i],prev[i])
                if b<=EPS:
                    small[i].add(p)
                elif a<=EPS:
                    raise ArithmeticError('uncertain point decision')
        prev=current
    result=[]
    for row in rows:
        i=int(row['rank'])-1
        p=select(small[i],set(),LAST)['return_first_of_three']
        interval=levels[i].get(p)
        result.append(dict(K=k,mode=i+1,p=p,printed=row['printed'],lo=str(interval[0]) if p else None,
                 hi=str(interval[1]) if p else None,verdict=verdict(interval,row['printed']) if p else 'missing'))
    return result


def cover(abc,l,r,rows,deadline):
    stack=[(l,r)]
    leaves=[]
    attempts=[]
    while stack:
        a,b=stack.pop()
        if time.perf_counter()>deadline:
            raise TimeoutError('subdivision time limit')
        try:
            leaf=check_stops(abc,a,b,rows)
        except ArithmeticError as exc:
            attempts.append(dict(l=a,r=b,why=str(exc)))
            if b-a<=1 or len(attempts)>500:
                return dict(complete=False,leaves=leaves,rejected=attempts)
            mid=(a+b)//2
            stack.extend([(mid,b),(a,mid)])
        else:
            leaves.append(leaf)
    if leaves[0]['l']!=l or leaves[-1]['r']!=r or any(a['r']!=b['l'] for a,b in zip(leaves,leaves[1:])):
        raise ArithmeticError('cover incomplete')
    return dict(complete=True,leaves=leaves,rejected=attempts)


def sources():
    return {k+'.py':digest(ROOT/'src'/(k+'.py')) for k in
         ('flexwindow','joint','degree','tabledata','cases','taylor','isolation','dispatch','study','hatchery')}


def prepare(h,prior,joint):
    evidence=joint/'table5.csv'
    if digest(evidence)!=read(joint/'summary.json')['hashes']['table5.csv']:
        raise ValueError('changed stopping summary')
    with evidence.open(encoding='utf-8-sig',newline='') as f:
        data=list(csv.DictReader(f))
    tasks=[]
    tests=[]
    inputs={}
    with Hatchery(prior) as prev:
        for g in models([5],('both',)):
            i=g['group']
            prior_raw=prev.result(name(g))['values']
            if prior_raw['model']!=g:
                raise ValueError('reference model changed')
            expected={x[0]:x[2] for x in prior_raw['rows'] if x[0]<=LAST}
            rows=[dict(rank=r['rank'],p=r['p'],printed=r['printed']) for r in data if int(r['group'])==i]
            if len(rows)!=5:
                raise ValueError('unexpected rank coverage')
            test=targets_for(i,rows,quadratic(g,expected))
            tests+=test
            inputs[i]=dict(model=g,expected={str(k):v for k,v in expected.items()},rows=rows)
    low,below=end(tests,-1)
    high,above=end(tests,1)
    if not all(safe(t,low,high) for t in tests):
        raise ArithmeticError('boundary witness')
    interval=[low,high]
    print('endpoint proposals',interval,below,above,flush=True)
    for i,data in inputs.items():
        h.put(f'case{i}',{**data,'interval':interval})
        tasks.append(step(f'group{i}','support_window','检查刚度区间内根序与停止窗口。',[f'case{i}']))
    h.plan(tasks,'一个支承值逐项相容，需独立检查其邻域。',cost='每个刚度分片至多 3×52 个控制多项式。')
    write(h.base/'order.json',dict(at=now(),source=sources(),protocol=read(ROOT/'inputs/JOINT_range.json'),
        horizon=HORIZON,den=DEN,rows=digest(evidence),interval=interval,below=below,above=above,
        outside=[BASE-DELTA,low-1,high+1,BASE+DELTA]))


def run(h,seconds):
    st=now()
    start=time.perf_counter()
    order=read(h.base/'order.json')
    curr=sources()
    if any(curr[k]!=order['source'][k] for k in ('flexwindow.py','joint.py','taylor.py','isolation.py')):
        raise ValueError('source changed')
    rc=0
    for task,status in h._status().items():
        if status=='done':
            continue
        if time.perf_counter()+15>start+seconds:
            break
        t=h.claim(task,seconds=900)
        q,=h.resolve(t).values()
        g=q['model']
        rows=q['rows']
        expected={int(k):v for k,v in q['expected'].items()}
        a,b=q['interval']
        cpu=time.process_time()
        abc=quadratic(g,expected)
        deadline=min(start+seconds-2,time.perf_counter()+865)
        data=dict(group=g['group'],scale=DEN)
        errors=[]
        try:
            data['pilot']=cover(abc,BASE-1000,BASE+1000,rows,deadline)
            data['range']=cover(abc,a,b,rows,deadline)
            data['point']=[point(abc,k,rows) for k in order['outside']]
            for key in ('pilot','range'):
                if not data[key]['complete']:
                    errors.append(data[key]['rejected'][-1])
        except (ArithmeticError,TimeoutError) as err:
            errors.append(str(err))
        data['cpu']=time.process_time()-cpu
        result=response(data,'刚度二次 Bernstein 族，正根区间及首次连续三步确认。','Ω',
            failed=bool(errors),anomalies=errors,assumptions=['表5理想固支改为共同有限无量纲刚度。'],
            hypothesis='是否精确依赖某一离散罚刚度？',gaps=['不涉及其他停止分支，不反推原代码。'])
        rc=int(bool(errors))
        record(h,t,result,[sys.executable,*sys.orig_argv[1:]],rc,source=curr)
        print(now(),task,len(data.get('range',{}).get('leaves',[])),errors,flush=True)
        if errors:
            break
    write(h.base/('session-'+uuid4().hex[:12]+'.json'),dict(start=st,end=now(),exit_code=rc,argv=sys.orig_argv,
          wall=time.perf_counter()-start,cpu=time.process_time()))
    if set(h._status().values())=={'done'}:
        stats=[]
        with_errors=[]
        totals=CounterValues(order['outside'])
        for i in range(1,7):
            d=h.result(f'group{i}')['values']
            for group in d['point']:
                for row in group:
                    if row['verdict']=='support':
                        totals[row['K']]+=1
                    else:
                        with_errors.append(dict(group=i,**row))
            stats.append(dict(group=i,pilot=len(d['pilot']['leaves']),cells=len(d['range']['leaves']),
                      rejected=len(d['range']['rejected']),cpu=d['cpu']))
        print('points',totals)
        if h.verify():
            raise ArithmeticError('queue integrity')
        write(h.base/'summary.json',dict(at=now(),stats=stats,interval=order['interval'],point_hits=totals,
             point_exceptions=with_errors,order=digest(h.base/'order.json')))
    return rc


def CounterValues(keys):
    return dict.fromkeys(keys,0)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=ROOT/'runs')
    p.add_argument('--run')
    p.add_argument('--resume')
    p.add_argument('--prior',type=Path,default=ROOT/'runs/P01/orders01')
    p.add_argument('--joint',type=Path,default=ROOT/'runs/P01/joint01')
    p.add_argument('--seconds',type=int,default=900)
    a=p.parse_args()
    with (Hatchery(a.resume) if a.resume else Hatchery.create(a.root,'P01',a.run or
            'window-'+uuid4().hex[:10],'JOINT')) as h:
        print(h.base,flush=True)
        if not a.resume:
            prepare(h,a.prior,a.joint)
        raise SystemExit(run(h,a.seconds))
