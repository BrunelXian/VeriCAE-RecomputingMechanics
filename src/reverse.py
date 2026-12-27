"""Independent thick-end Taylor expansion of Table 6 in the original spectral scale."""
from copy import deepcopy
from fractions import Fraction as Q
import argparse
import hashlib
from pathlib import Path
import sys
import time
from uuid import uuid4

from .study import Hatchery,record,response,step
from .dispatch import now,digest,read,write
from .taylor import Expansion
from .degree import BITS,HORIZON,name,models,ROOT,versions
from .isolation import isolate


def reverse(g):
    if g['table']!=6:
        raise ValueError('table 6 only')
    p=deepcopy(g['params'])
    b,h=Q(str(p['ab'])),Q(str(p['ah']))
    if p['S'] or p['S1'] or p['K'] or b!=h:
        raise ValueError('unsupported taper model')
    p['ab'],p['ah']=str(1/b),str(1/h)
    p['left'],p['right']=p['right'],p['left']
    p['bodyL'],p['bodyR']=p['bodyR'],p['bodyL']
    orig,m=Expansion(g['params']),Expansion(p)
    if (m.mean!=orig.mean/(b*h) or m.ratio!=1/orig.ratio or
        m.right[2]!=orig.left[2]/(b*h) or m.left[2]!=orig.right[2]/(b*h)):
        raise ArithmeticError('mass or bending scale mismatch')
    return p,h


def evaluate(g,end,deadline):
    p,h=reverse(g)
    m=Expansion(p)
    c=m.columns(end)
    rows=[]
    notes=[]
    scale=1<<BITS
    for k,poly,_ in m.determinants(c):
        if time.perf_counter()>deadline:
            raise TimeoutError('end of budget')
        # z_tilde = z/h^2. Isolate in physical z, hence same interval and absolute tolerance.
        det=tuple(a/h**(2*i) for i,a in enumerate(poly))
        tag=hashlib.sha256(','.join(map(str,det)).encode('ascii')).hexdigest()
        exact=[]
        try:
            pairs=isolate(det,g['modes'],bits=BITS,horizon=HORIZON)
            for a,b in pairs:
                if (a*scale).denominator!=1 or (b*scale).denominator!=1 or a>b:
                    raise ArithmeticError('invalid reported width')
                exact.append([int(a*scale),int(b*scale)])
            if any(b>=c for (_,b),(c,_) in zip(exact,exact[1:])):
                raise ArithmeticError('adjacent root intervals overlap')
            state='full' if len(pairs)==g['modes'] else 'few'
        except ArithmeticError as exc:
            notes.append(dict(p=k,reason=str(exc)))
            state='unresolved'
            exact=[]
        rows.append([k,len(det)-1,tag,state,exact])
    return dict(model=g,reversed_model=p,omega_ratio=str(h),first=3,last=end,scale=scale,
                searched_up_to=2**HORIZON,columns=['p','det_degree_z','sha256_comma_joined_rational_coefficients',
                'state','z_pairs_times_scale'],rows=rows,notes=notes)


def run(h,setup,end,seconds):
    start=time.perf_counter()
    current=now()
    cases=list(models([6]))
    source={**versions(),'reverse.py':digest(__file__)}
    if setup:
        order=dict(at=current,tables=[6],which=['primary','both'],end=end,source=source,
             task_count=len(cases),protocol=read(ROOT/'inputs/REVERSE.json'),bits=BITS,horizon=HORIZON)
        tasks=[]
        for g in cases:
            key=name(g)
            h.put('m_'+key,dict(model=g,end=end))
            tasks.append(step(key,'reverse','粗端截断并转回原标度求根。',['m_'+key]))
        h.plan(tasks,'单中心正向在表6 α=2 时失效。交换两端重建，保留前向失败。',
               cost='24组两套支承，单进程逐工况。')
        write(h.base/'order.json',order)
    order=read(h.base/'order.json')
    if any(source[k]!=order['source'][k] for k in ['reverse.py','taylor.py','isolation.py','cases.py']):
        raise ValueError('reuse requires unchanged source')
    rc=0
    for i,g in enumerate(cases,1):
        key=name(g)
        if h._status()[key]=='done':
            continue
        if time.perf_counter()>start+seconds-25:
            break
        if i%6==1:
            print(now(),i,'/',len(cases),key,flush=True)
        t=h.claim(key,seconds=180)
        data=h.resolve(t)['m_'+key]
        if data['model']!=g or data['end']!=order['end']:
            raise ValueError('configuration has changed')
        cpu=time.process_time()
        try:
            values=evaluate(g,data['end'],start+seconds-1)
            values['cpu_s']=time.process_time()-cpu
            notes=values['notes']
        except (ValueError,TimeoutError,ArithmeticError) as exc:
            values={}
            notes=[str(exc)]
            rc=1
        r=response(values,'粗端有理数单中心递推，变量仍采用原 z=Ω²。','z=Omega²',
              failed=bool(rc),anomalies=notes,assumptions=['梁段反向，右端刚度及质量比采用局部标度。'],
              hypothesis='若丢根源于细端 Taylor 展开的解析性限制，则改换中心可恢复原物理模型的谱。',
              gaps=['未确定论文是否使用坐标反向。'])
        record(h,t,r,[sys.executable,*sys.orig_argv[1:]],rc,source=source)
        if rc:
            print(notes)
            break
    status=h._status()
    result=dict(at=now(),started=current,command=sys.orig_argv,code=rc,
                wall=time.perf_counter()-start,process_cpu=time.process_time(),
                done=sum(v=='done' for v in status.values()),tasks=len(status))
    write(h.base/('session-'+uuid4().hex[:12]+'.json'),result)
    print(result)
    return rc


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run')
    parser.add_argument('--resume')
    parser.add_argument('--root',default='runs')
    parser.add_argument('--through',type=int,default=128)
    parser.add_argument('--seconds',type=int,default=1200)
    opt=parser.parse_args()
    with (Hatchery(opt.resume) if opt.resume else Hatchery.create(opt.root,'P01',
          opt.run or 'reverse-'+uuid4().hex[:10],'REG')) as queue:
        print(queue.base,flush=True)
        raise SystemExit(run(queue,not opt.resume,opt.through,opt.seconds))
