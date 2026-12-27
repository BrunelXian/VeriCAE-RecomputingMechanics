"""Finite-order spectra by exact integer root isolation. One retryable job per model."""
import argparse
from datetime import datetime
import hashlib
from pathlib import Path
import sys
import time
from uuid import uuid4

from .tabledata import groups,ROOT
from .penalty import substitute
from .dispatch import digest,now,write,read
from .isolation import isolate
from .taylor import Expansion
from .study import Hatchery,step,record,response

BITS=48
HORIZON=20
FILES='degree taylor isolation tabledata cases penalty study dispatch host hatchery'.split()


def models(tables=range(1,10),which=('primary','both')):
    for g in groups():
        if g['table'] not in tables:
            continue
        for k in which:
            m=g if k=='primary' else substitute(g,k)
            if k!='primary' and 'primary' in which and m['params']==g['params']:
                continue
            yield m


def name(m):
    return 'q%dg%02d_%s'%(m['table'],m['group'],m['variant'])


def versions():
    return {k+'.py':digest(ROOT/'src'/(k+'.py')) for k in FILES}


def request(h,tables,which,end):
    tasks=[]
    if not 3<=end<=200 or len(tables)!=len(set(tables)) or len(which)!=len(set(which)):
        raise ValueError('invalid order range or duplicate requests')
    for m in models(tables,which):
        task=name(m)
        h.put('m_'+task,dict(model=m,end=end,bits=BITS,horizon=HORIZON))
        tasks.append(step(task,'exact_series',f'幂次 3 至 {end}，隔离前 {m["modes"]} 个不同正根。',['m_'+task]))
    h.plan(tasks,'按工况分片，不将印刷目标值传给求解器。理想约束与有限支承为并列解释。',
           cost='一组至多126个截断行列式，统一搜索上界，分片可续。')
    protocols={k:read(ROOT/('inputs/'+k+'.json')) for k in ['DEG','DEG_bounds','DEG_PEN','PEN']}
    write(h.base/'order.json',dict(at=now(),tables=tables,which=which,end=end,source=versions(),
              task_count=len(tasks),protocols=protocols))


def evaluate(data,deadline):
    c=data['model']
    modes=c['modes']
    prec=data['bits']
    h=data['horizon']
    scale=1<<prec
    ex=Expansion(c['params'])
    columns=ex.columns(data['end'])
    rows=[]
    notes=[]
    for p,polynomial,_ in ex.determinants(columns):
        if time.perf_counter()>=deadline:
            raise TimeoutError('reached time allowance')
        exact=[]
        tag=hashlib.sha256(','.join(map(str,polynomial)).encode('ascii')).hexdigest()
        try:
            pairs=isolate(polynomial,modes,bits=prec,horizon=h)
            for lo,hi in pairs:
                if (lo*scale).denominator!=1 or (hi*scale).denominator!=1 or lo>hi:
                    raise ArithmeticError('unexpected dyadic refinement')
                exact.append([int(lo*scale),int(hi*scale)])
            if any(b>=c for (_,b),(c,_) in zip(exact,exact[1:])):
                raise ArithmeticError('adjacent root intervals overlap')
            state='full' if len(pairs)==modes else 'few'
        except ArithmeticError as exc:
            notes.append(dict(p=p,reason=str(exc)))
            state='unresolved'
            exact=[]
        rows.append([p,len(polynomial)-1,tag,state,exact])
    return dict(model=c,first=3,last=data['end'],scale=scale,searched_up_to=2**h,
                columns=['p','det_degree_z','sha256_comma_joined_rational_coefficients','state','z_pairs_times_scale'],
                rows=rows,notes=notes)


def run(h,seconds,until):
    order=read(h.base/'order.json')
    source=versions()
    state=h.snapshot()['status']
    for f in ['degree.py','isolation.py','taylor.py','tabledata.py','penalty.py','cases.py']:
        if order['source'][f]!=source[f]:
            raise ValueError('changed numerical source '+f)
    tasks={name(m):m for m in models(order['tables'],order['which'])}
    if state.keys()!=tasks.keys() or not all(k in ('ready','done') for k in state.values()):
        raise ValueError('review damaged, failed or interrupted tasks and retry before resuming')
    started=now()
    begin=time.perf_counter()
    end=begin+seconds
    if until:
        end=min(end,begin+(datetime.fromisoformat(until)-datetime.fromisoformat(started)).total_seconds())
    rc=0
    count=0
    for idx,(key,g) in enumerate(tasks.items(),1):
        if state[key]=='done':
            continue
        if time.perf_counter()+20>=end:
            break
        if idx%8==1:
            print(now(),key,idx,'/',len(tasks),flush=True)
        t=h.claim(key,seconds=240)
        data=h.resolve(t)['m_'+key]
        if data!=dict(model=g,bits=BITS,horizon=HORIZON,end=order['end']):
            raise ValueError('solver input changed')
        start=time.process_time()
        try:
            results=evaluate(data,end-2)
            results['cpu_s']=time.process_time()-start
            notes=results['notes']
        except (ArithmeticError,TimeoutError,ValueError) as exc:
            rc=1
            results={}
            notes=[str(exc)]
        r=response(results,'通式幂级数递推及有理数行列式。以正区间变号数和整数二分隔离正根。','z=Omega²',
             failed=rc!=0,anomalies=notes,gaps=['频率截断，不对未检验的高阶谱或根的物理身份作保证。'],
             hypothesis='按相邻变化选出的近似值可能因奇偶或零系数提前停止。')
        record(h,t,r,[sys.executable,*sys.orig_argv[1:]],rc,source=source)
        if rc:
            print(key,notes,flush=True)
            break
        count+=1
    state=h.snapshot()['status']
    observed=dict(at=now(),started=started,cmd=sys.orig_argv,code=rc,added=count,wall=time.perf_counter()-begin,
                  process_cpu=time.process_time(),done=sum(v=='done' for v in state.values()),tasks=len(tasks))
    write(h.base/('session-'+uuid4().hex[:12]+'.json'),observed)
    print(observed)
    return rc


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',default='runs')
    p.add_argument('--run')
    p.add_argument('--resume')
    p.add_argument('--tables',type=int,nargs='+',choices=range(1,10),default=list(range(1,10)))
    p.add_argument('--which',nargs='+',choices=['primary','both'],default=['primary','both'])
    p.add_argument('--through',type=int,default=128)
    p.add_argument('--seconds',type=int,default=1800)
    p.add_argument('--until')
    a=p.parse_args()
    with (Hatchery(a.resume) if a.resume else Hatchery.create(a.root,'P01',a.run or 'degrees-'+uuid4().hex[:10],'DEG')) as hatch:
        print(hatch.base,flush=True)
        if not a.resume:
            request(hatch,a.tables,a.which,a.through)
        raise SystemExit(run(hatch,a.seconds,a.until))
