"""Complete Fig. 6 on the independently re-read log scale, with exact reuse."""
import argparse
from decimal import Decimal as D,localcontext
import sys
import time
from uuid import uuid4
from pathlib import Path
from .surface import ROOT,physical,positions,COLUMNS
from .study import Hatchery,step,response,record
from .dispatch import now,digest,read,write
from .ritz import assemble,certify,signature


def axes(i,j):
    if not all(isinstance(k,int) and 0<=k<=110 for k in (i,j)):
        raise ValueError('plot index')
    with localcontext() as ctx:
        ctx.prec=25
        return tuple(str(D(10)**(7-D(k)/10)) for k in (i,j))


def params(key,i,j):
    if key not in ('6A','6B'):
        raise ValueError('Fig. 6 only')
    case=physical(key,0,0)
    kr,kt=axes(i,j)
    case['left']=[kt,kr]
    return case


def origin(key,i,j):
    if min(i,j)>=10:
        return 'original'
    if key=='6A' and i%10==0 and j%10==0:
        return 'shift'
    return 'new'


def chunks():
    for key in ('6A','6B'):
        new=[ij for ij in positions(key,10) if origin(key,*ij)=='new']
        for j in range(0,len(new),150):
            yield f'outer_{key}_{j//150:02d}',dict(key=key,indices=[list(p) for p in new[j:j+150]])


def precheck():
    for k in ('6A','6B'):
        for i in range(10,111):
            j=120-i
            if params(k,i,j)!=physical(k,i-10,j-10):
                raise ValueError('overlap axis mismatch')
        if axes(0,0)!=('10000000','10000000') or axes(110,110)!=('0.0001','0.0001'):
            raise ValueError('axis limits')


def solve(chunk,deadline):
    rows=[]
    for i,j in chunk['indices']:
        if time.perf_counter()>=deadline:
            raise TimeoutError('tile incomplete')
        system=assemble(params(chunk['key'],i,j),16)
        zero=signature(system,0,lower=True)
        root=certify(system,1,radius='1e-10')
        if not root['certified'] or '-' in zero:
            raise ArithmeticError('raise cutoff or recheck stability at '+str([i,j]))
        rows.append([i,j,root['lo'],root['hi'],16,zero,root['lower_pivots'],root['upper_pivots']])
    return dict(key=chunk['key'],columns=COLUMNS,data=rows)


def run(h,setup,seconds):
    precheck()
    start=time.perf_counter()
    began=now()
    source={k+'.py':digest(ROOT/'src'/(k+'.py')) for k in
        ('newedge','surface','ritz','cases','dispatch','study','host','hatchery')}
    if setup:
        tasks=[]
        for name,request in chunks():
            h.put('m_'+name,request)
            tasks.append(step(name,'extend','按重读的对数刻度补外侧一格，已有位置不重复。',['m_'+name]))
        h.plan(tasks,'独立刻度计量明确了原图两轴范围，保留初次计算，新增原先未覆盖的参数带。',
                    cost='每片≤150点，单进程。',evidence=digest(ROOT/'inputs/FIG_v2.json'))
        write(h.base/'order.json',dict(at=now(),source=source,protocol=read(ROOT/'inputs/FIG_v2.json')))
    order=read(h.base/'order.json')
    for f in ['newedge.py','surface.py','ritz.py','cases.py']:
        if source[f]!=order['source'][f]:
            raise ValueError('changed source')
    rc=0
    for name,request in chunks():
        if h._status()[name]=='done':
            continue
        if time.perf_counter()-start>seconds-30:
            break
        if name.endswith(('00','05','10')):
            print(now(),name,flush=True)
        t=h.claim(name,seconds=180)
        v=h.resolve(t)['m_'+name]
        if v!=request:
            raise ValueError('changed indices')
        cpu=time.process_time()
        try:
            result=solve(v,start+seconds-2)
            result['cpu_s']=time.process_time()-cpu
            notes=[]
        except (TimeoutError,ValueError,ArithmeticError) as err:
            result={}
            notes=[str(err)]
            rc=1
        r=response(result,'补算独立核对的两条边缘带，采用相同的有理数夹界。','lambda',
                   failed=bool(rc),anomalies=notes,hypothesis='检查饱和区是否改变影响排序。')
        record(h,t,r,[sys.executable,*sys.orig_argv[1:]],rc,source=source)
        if rc:
            print(notes)
            break
    status=h._status()
    summary=dict(start=began,end=now(),wall=time.perf_counter()-start,cpu=time.process_time(),
          done=sum(v=='done' for v in status.values()),tasks=len(status),cmd=sys.orig_argv,code=rc)
    write(h.base/('session-'+uuid4().hex[:12]+'.json'),summary)
    print(summary)
    return rc


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',default='runs')
    p.add_argument('--run')
    p.add_argument('--resume')
    p.add_argument('--seconds',type=int,default=1200)
    a=p.parse_args()
    with (Hatchery(a.resume) if a.resume else Hatchery.create(a.root,'P01',
        a.run or 'outer-'+uuid4().hex[:10],'FIG')) as h:
        print(h.base,flush=True)
        raise SystemExit(run(h,not a.resume,a.seconds))
