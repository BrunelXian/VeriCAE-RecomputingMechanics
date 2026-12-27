"""Delayed convergence in the cone examples of Table 8, independent axial-load controls."""
import argparse
from copy import deepcopy
from fractions import Fraction as Q
from pathlib import Path
from uuid import uuid4
import sys
import hashlib
import time
from .degree import BITS,HORIZON,ROOT,name,models,versions
from .dispatch import digest,now,read,write
from .study import Hatchery,record,response,step
from .isolation import isolate,distance
from .taylor import Expansion
from .ritz import solve_case
from .digitize import export_csv
from .ordercheck import unpack,ranges,mid


def experiments():
    for m in models([8],('primary',)):
        i=m['group']
        if i>6:
            break
        yield f'forward{i}',dict(model=m,start=129,end=300,reverse=False)
        yield f'backward{i}',dict(model=m,start=3,end=128,reverse=True)
        if i==1:
            for s in (0,10,25):
                other=deepcopy(m)
                other['params']['S']=s
                other['variant']=f'load{s}'
                yield other['variant'],dict(model=other,start=3,end=300,reverse=False)


def local_model(model,reverse):
    p=deepcopy(model)
    if not reverse:
        return p,Q(1)
    b,h=Q(str(p['ab'])),Q(str(p['ah']))
    ratio=b*h**3
    p.update(ab=str(1/b),ah=str(1/h),left=model['right'],right=model['left'],
             bodyL=model['bodyR'],bodyR=model['bodyL'],K=str(Q(str(model['K']))/ratio),
             S=str((Q(str(model['S']))+Q(str(model['S1'])))/ratio),S1=str(-Q(str(model['S1']))/ratio))
    return p,h


def evaluate(request,deadline):
    model=request['model']
    p,h=local_model(model['params'],request['reverse'])
    m=Expansion(p)
    rows=[]
    notes=[]
    scale=1<<BITS
    levels=m.columns(request['end'])
    for k,poly,_ in m.determinants(levels,request['start']):
        if time.perf_counter()>deadline:
            raise TimeoutError('time limit')
        det=tuple(v/h**(2*i) for i,v in enumerate(poly)) if h!=1 else poly
        tag=hashlib.sha256(','.join(map(str,det)).encode('ascii')).hexdigest()
        exact=[]
        try:
            pairs=isolate(det,model['modes'],bits=BITS,horizon=HORIZON)
            for a,b in pairs:
                if (a*scale).denominator!=1 or (b*scale).denominator!=1 or a>b:
                    raise ArithmeticError('dyadic width out of range')
                exact.append([int(a*scale),int(b*scale)])
            if any(b>=c for (_,b),(c,_) in zip(exact,exact[1:])):
                raise ArithmeticError('overlapping root intervals')
            state='full' if len(pairs)==model['modes'] else 'few'
        except ArithmeticError as err:
            notes.append(dict(p=k,reason=str(err)))
            state='unresolved'
            exact=[]
        rows.append([k,len(det)-1,tag,state,exact])
    result=dict(model=model,local_model=p,omega_ratio=str(h),first=request['start'],last=request['end'],scale=scale,
            searched_up_to=2**HORIZON,columns=['p','det_degree_z','coefficient_sha256','state','z_pairs_times_scale'],
            rows=rows,notes=notes)
    if model['variant'] in ('load0','load25'):
        check=solve_case(model['params'],model['modes'])
        if not all(x['certified'] for x in check['trials'][-1]['roots']):
            raise ArithmeticError('check the continuum benchmark')
        result['continuum']=check
    return result


def source_versions():
    return {**versions(),**{k+'.py':digest(ROOT/'src'/(k+'.py'))
            for k in ('ritz','late','digitize','ordercheck')}}


def setup(h):
    orders=[]
    for task,req in experiments():
        h.put('m_'+task,req)
        orders.append(step(task,'late','原支承与轴力换算，剖分截断次数影响。',['m_'+task]))
    h.plan(orders,'核查表 8 前六组的缓慢收敛和高轴力影响。基准保留，不改写已核查范围。',
           cost='逐工况求 5 根，最高幂 300。')
    write(h.base/'order.json',dict(at=now(),protocol=read(ROOT/'inputs/LATE.json'),
                                  source=source_versions()))


def analyse(h,prior,reference):
    results=[]
    samples=[]
    with Hatchery(prior) as prev,Hatchery(reference) as ref:
        for key,req in experiments():
            data=h.result(key)['values']
            g=req['model']
            if g!=data['model']:
                raise ValueError('changed case')
            j=g['group']
            variant=g['variant']
            if req['start']==129:
                original=prev.result(name(g))['values']
                if original['model']!=g or original['scale']!=data['scale'] or original['last']!=128:
                    raise ValueError('no compatible earlier scan')
                data['rows']=original['rows']+data['rows']
                data['first']=3
            if 'continuum' in data:
                continuum=data['continuum']
            else:
                role='primary' if variant=='primary' else 'literal'
                continuum=ref.result(f't8g{j:02d}_'+role)['values']
                if Expansion(continuum['inputs']).__dict__!=Expansion(g['params']).__dict__:
                    raise ValueError('continuum mismatch')
            for r in continuum['trials'][-1]['roots']:
                k=r['mode']
                if not r['certified']:
                    raise ValueError('missing certificate')
                limit=(Q(r['lo']),Q(r['hi']))
                d=unpack(data,k)
                hit=[p for p,t in d.items() if distance(t['value'],limit)[0]==0]
                stable=[p for p,t in d.items() if t['small']]
                three=[p for p in stable if p-1 in stable and p-2 in stable]
                def err(p):
                    return mid(distance(d[p]['value'],limit)) if p in d else ''
                def first(flag):
                    return min(flag,default=None)
                steps=range(data['first'],data['last']+1)
                results.append(dict(task=key,group=j,mode=k,S=str(g['params']['S']),
                        direction='reverse' if req['reverse'] else 'forward',reference_lo=str(limit[0]),
                        reference_hi=str(limit[1]),first_stop=first(stable),error_stop=err(first(stable)),
                        first_three=first(three),error_three=err(first(three)),
                        first_overlap=first(hit),overlap_p=ranges(hit),accepted_step=ranges(stable),
                        missing=ranges(set(steps)-d.keys()),
                        later_exit=bool(stable and max(set(steps)-set(stable),default=0)>first(stable)),
                        error128=err(128),last=data['last'],last_error=err(data['last']),
                        last_overlap=data['last'] in hit))
                for p in steps:
                    t=d.get(p,{})
                    samples.append(dict(task=key,mode=k,p=p,estimated=mid(t.get('value')),
                            error=err(p),delta_Omega=mid(t.get('delta')),step=t.get('small',''),overlap=p in hit))
    export_csv(h.base/'convergence.csv',results)
    export_csv(h.base/'samples.csv',samples)
    summary=dict(at=now(),checks=h.verify(),groups=len(results),
         coverage={prefix:sum(r['task'].startswith(prefix) and r['last_overlap'] for r in results)
             for prefix in ['forward','backward','load0','load10','load25']},
         hashes={n:digest(h.base/n) for n in ['convergence.csv','samples.csv']},
         prior=digest(prior/'order.json'),reference=digest(reference/'order.json'))
    write(h.base/'summary.json',summary)
    print(summary)


def run(h,seconds):
    start=time.perf_counter()
    began=now()
    source=source_versions()
    order=read(h.base/'order.json')
    for f in ('late.py','taylor.py','isolation.py','ritz.py','cases.py'):
        if source[f]!=order['source'][f]:
            raise ValueError('numerical source changed')
    rc=0
    for key,req in experiments():
        if h._status()[key]=='done':
            continue
        if time.perf_counter()-start>seconds-120:
            break
        print(now(),key,flush=True)
        t=h.claim(key,seconds=600)
        data=h.resolve(t)['m_'+key]
        if data!=req:
            raise ValueError('input changed')
        cpu=time.process_time()
        try:
            out=evaluate(data,min(start+seconds-1,time.perf_counter()+580))
            out['cpu_s']=time.process_time()-cpu
            notes=out['notes']
        except (ArithmeticError,ValueError,TimeoutError) as err:
            notes=[str(err)]
            out={}
            rc=1
        r=response(out,'有理数递推和整数隔根，比较两方向与多种轴力。','z=Omega²',
            failed=bool(rc),anomalies=notes,hypothesis='实测慢收敛能否由展开方向缓解？',
            gaps=['无作者逐阶根和选取本征值的记录。'])
        record(h,t,r,[sys.executable,*sys.orig_argv[1:]],rc,source=source)
        if rc:
            print(notes,flush=True)
            break
    st=h._status()
    write(h.base/('session-'+uuid4().hex[:12]+'.json'),dict(start=began,end=now(),code=rc,
           done=sum(v=='done' for v in st.values()),tasks=len(st),cpu=time.process_time(),
           wall=time.perf_counter()-start,command=sys.orig_argv))
    return rc


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',default='runs')
    p.add_argument('--run')
    p.add_argument('--resume')
    p.add_argument('--seconds',type=int,default=2700)
    p.add_argument('--prior',type=Path,default='runs/P01/orders01')
    p.add_argument('--reference',type=Path,default='runs/P01/ritz01')
    a=p.parse_args()
    with (Hatchery(a.resume) if a.resume else Hatchery.create(a.root,'P01',
              a.run or 'late-'+uuid4().hex[:10],'LATE')) as hatch:
        print(hatch.base,flush=True)
        if not a.resume:
            setup(hatch)
        rc=run(hatch,a.seconds)
        if all(v=='done' for v in hatch._status().values()):
            analyse(hatch,a.prior,a.reference)
        raise SystemExit(rc)
