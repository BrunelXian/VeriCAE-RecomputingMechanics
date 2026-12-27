"""Bound the first modes on the six graph domains in pre-registered increments."""
import argparse
import sys
import time
from datetime import datetime
from decimal import Decimal,localcontext
from fractions import Fraction
from pathlib import Path
from uuid import uuid4
from .cases import model
from .dispatch import digest,now,read,write
from .ritz import assemble,certify,signature
from .study import Hatchery,record,response,step

ROOT=Path(__file__).resolve().parents[1]
LEVELS=(1,2,5,10)
NAMES=('2','3','4A','4B','5','6A','6B','7')
COLUMNS=('i','j','lo','hi','cut','zero','lower','upper')
BATCH=240


def length(key):
    return 110 if key.startswith('6') else 100


def coordinates(key,i,j):
    if key not in NAMES or not all(type(k) is int and 0<=k<=length(key) for k in (i,j)):
        raise ValueError('surface or index')
    if key.startswith('6'):
        with localcontext() as ctx:
            ctx.prec=25
            return tuple(str(Decimal(10)**(6-Decimal(k)/10)) for k in (i,j))
    if key=='7':
        return tuple(str(Fraction(100-k,2)) for k in (i,j))
    return str(Fraction(i,20 if key=='5' else 50)),str(Fraction(j,10 if key.startswith('4') else (20 if key=='5' else 50)))


def physical(key,i,j):
    a,b=coordinates(key,i,j)
    clamp=('fixed','fixed')
    if key=='2':
        return model(left=clamp,bodyR=(1,a,b))
    if key=='3':
        return model(left=clamp,bodyR=(a,b,1))
    if key.startswith('4'):
        rl,tr=(5,10) if key=='4A' else (10,5)
        return model(left=('fixed',rl),right=(tr,0),bodyR=(a,0,0),S=b)
    if key=='5':
        return model(ab='1.1',ah='1.1',right=('fixed',1),bodyL=(a,b,'0.4'))
    if key.startswith('6'):
        return model(ab='1.5',ah='1.5',left=(b,a),right=(100,1),bodyR=('0.8',0,0),
                     S='50.625' if key=='6A' else 10)
    if key=='7':
        return model(ab='0.9',ah='0.9',S=a,K=b,left=clamp)


def positions(key,factor):
    if factor not in LEVELS:
        raise ValueError('bad factor')
    r=range(0,length(key)+1,10//factor)
    return [(i,j) for i in r for j in r]


def increments(key,factor):
    prev=LEVELS[:LEVELS.index(factor)]
    return [(i,j) for i,j in positions(key,factor) if
            all(i%(10//f) or j%(10//f) for f in prev)]


def jobs(names=NAMES,maximum=10):
    for level in LEVELS:
        if level>maximum:
            break
        for key in names:
            points=increments(key,level)
            for k in range(0,len(points),BATCH):
                yield f'g{level:02d}_{key}_{k//BATCH:03d}',key,level,points[k:k+BATCH]


def solve(key,ij):
    params=physical(key,*ij)
    attempts=[]
    for cut in (16,24,32):
        sysm=assemble(params,cut)
        zero=signature(sysm,0,lower=True)
        if '-' in zero:
            raise ArithmeticError('unable to establish stability')
        r=certify(sysm,1,radius='1e-10')
        if r['certified']:
            return [*ij,r['lo'],r['hi'],cut,zero,r['lower_pivots'],r['upper_pivots']],attempts
        attempts.append(dict(point=ij,root=r))
    raise ArithmeticError('inertia test inconclusive at '+str((key,ij,attempts)))


def sources():
    return {n+'.py':digest(ROOT/'src'/(n+'.py')) for n in
            ['surface','cases','dispatch','ritz','study','host','hatchery']}


def generate(root,run,names=NAMES,maximum=10):
    if maximum not in LEVELS or not names or len(set(names))!=len(names) or not set(names)<=set(NAMES):
        raise ValueError('invalid campaign')
    h=Hatchery.create(root,'P01',run,'FIG')
    try:
        config=dict(names=names,maximum=maximum,columns=COLUMNS,batch=BATCH,
                    protocols=[read(ROOT/'inputs'/n) for n in ['FIG.json','FIG_grid.json']],
                    source=sources())
        h.put('configuration',config)
        orders=[]
        for task,key,level,pts in jobs(names,maximum):
            orders.append(step(task,'surface',f'图 {key} 第 {level} 倍网格本批 {len(pts)} 个新位置。独立求第一频率参数区间。',['configuration']))
        h.plan(orders,'分层、分图、分支，在 10 倍网格整数坐标上去重。每片独立，可恢复。',
               cost='单核逐点，每片至多 240 个位置。')
        write(h.base/'order.json',dict(at=now(),source=sources(),names=names,maximum=maximum,
              size=sum(len(t[3]) for t in jobs(names,maximum)),tasks=len(orders)))
        return h
    except BaseException:
        h.close()
        raise


def run(h,until=None,factor=10,seconds=None):
    start=time.perf_counter()
    began=now()
    limit=(float('inf') if seconds is None else seconds)+start
    if until:
        end=datetime.fromisoformat(until)
        room=(end-datetime.fromisoformat(began)).total_seconds()
        limit=min(limit,room+start)
    order=read(h.base/'order.json')
    state=h.snapshot()['status']
    graph=list(jobs(order['names'],order['maximum']))
    if {g[0] for g in graph}!=state.keys() or any(v not in ('ready','done') for v in state.values()):
        raise ValueError('review status, recover expired jobs, retry failures explicitly before continuing')
    source=sources()
    if any(order['source'][f]!=source[f] for f in ('surface.py','cases.py','ritz.py')):
        raise ValueError('solver or grid version changed')
    completed=0
    skipped=0
    active=None
    rc=0
    for task,key,level,pts in graph:
        if level>factor:
            break
        if state[task]=='done':
            skipped+=len(pts)
            continue
        if (active!=(level,key)):
            active=(level,key)
            print(now(),key,'refinement',level,'new',completed,'reused',skipped,flush=True)
        if time.perf_counter()+2>=limit:
            break
        t=h.claim(task,seconds=180)
        cfg=h.resolve(t)['configuration']
        if (cfg['names']!=order['names'] or cfg['maximum']!=order['maximum'] or
            cfg['columns']!=list(COLUMNS) or cfg['batch']!=BATCH or cfg['source']!=order['source']):
            raise ValueError('order not traceable to frozen input')
        cpu=time.process_time()
        data=[]
        refined=[]
        errors=[]
        try:
            for ij in pts:
                if time.perf_counter()+1>=limit:
                    raise TimeoutError('time budget reached, partial tile retained')
                row,trials=solve(key,ij)
                data.append(row)
                refined.extend(trials)
        except (ValueError,ArithmeticError,TimeoutError) as err:
            errors.append(str(err))
        values=dict(key=key,factor=level,columns=COLUMNS,data=data,retries=refined,
                    cpu_s=time.process_time()-cpu)
        result=response(values,'积分 Legendre 基，零点和双端有理数惯性检查，按位置升阶。','lambda',
                   failed=bool(errors),anomalies=errors,
                   assumptions=['仅检验给定参数及边界解释。图 6 的插入坐标按 25 位有效数字取整。'],
                   hypothesis='原图可按共同参数网格核对，读数只给区间。',
                   next_action='独立检查图面标尺、局部与全程变化。')
        record(h,t,result,['python',*sys.orig_argv[1:]],int(bool(errors)),source=source)
        if errors:
            print(errors,flush=True)
            rc=1
            break
        completed+=len(pts)
    write(h.base/('session-'+uuid4().hex[:12]+'.json'),dict(start=began,end=now(),
          wall_s=time.perf_counter()-start,cpu_s=time.process_time(),argv=sys.orig_argv,
          until=until,factor=factor,completed=completed,reused=skipped,source=source,code=rc))
    print(now(),'added',completed,'reused',skipped,'exit',rc,flush=True)
    return rc


def main():
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument('--run')
    mode.add_argument('--resume')
    p.add_argument('--root',default='runs')
    p.add_argument('--names',nargs='+',choices=NAMES,default=NAMES)
    p.add_argument('--maximum',type=int,choices=LEVELS,default=10)
    p.add_argument('--factor',type=int,choices=LEVELS,default=10)
    p.add_argument('--until',help='ISO 8601 absolute stop time with offset')
    p.add_argument('--seconds',type=int)
    a=p.parse_args()
    with (Hatchery(a.resume) if a.resume else generate(a.root,a.run or 'fig-'+uuid4().hex[:10],a.names,a.maximum)) as h:
        print(h.base,flush=True)
        return run(h,a.until,a.factor,a.seconds)


if __name__=='__main__':
    raise SystemExit(main())
