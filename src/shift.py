"""FIG6: a post hoc discrete hypothesis about the two logarithmic axes."""
import argparse
import csv
from pathlib import Path
import sys
from decimal import Decimal as D
from .surface import Hatchery,physical
from .dispatch import digest,now,read,write
from .plotcheck import comparison,statistics,export_csv
from .ritz import assemble,certify,signature
from .study import step,response,record


def undertake(h,base,table,plot):
    protocol=read('inputs/FIG_shift.json')
    setup=read('inputs/FIG_grid.json')
    cuts=range(-10,111,10)
    cal=read(plot/'calibration.json')
    with (plot/'grid.csv').open(encoding='utf-8-sig') as f:
        ref={(row['figure'],int(row['i']),int(row['j'])):row for row in csv.DictReader(f) if row['figure']=='6'}
    if digest(plot/'grid.csv')!=cal['points'] or not all(s['frame_check'] for s in cal['stats']):
        raise ValueError('calibration mismatch')
    frames={str(s['figure']):s for s in cal['stats']}
    with Hatchery(base) as old:
        v=old.result('g01_6A_000')
        if v['evidence']['raw_sha256']!=read(protocol['trigger'])['raw']['g01_6A_000']:
            raise ValueError('changed reference result')
    old_rows=v['values']['data']
    values={(i,j):(lo,hi) for i,j,lo,hi,*_ in old_rows}
    extra={}
    for i in cuts:
        for j in cuts:
            if (i,j) not in values:
                case=physical('6A',max(0,i),max(0,j))
                case['left']=[str(D(10)**(6-j//10)),str(D(10)**(6-i//10))]
                extra[i,j]=case
    request=dict(protocol=protocol,original=setup,points=[[i,j,m] for (i,j),m in extra.items()])
    if h.snapshot()['status'].get('edges')=='done':
        if h.verify() or h.result('edges')['status']!='done':
            raise ValueError('edge evidence not verified')
        src=h.snapshot()['inputs']['supplement']
        if read(h.base/src['path'])!=request:
            raise ValueError('changed protocol or input')
    else:
        edges(h,request,protocol)
    completed=h.result('edges')['values']
    if len(completed)!=len(extra) or {(a['i'],a['j']) for a in completed}!=set(extra):
        raise ValueError('edge coverage')
    for a in completed:
        values[a['i'],a['j']]=(a['lo'],a['hi'])
    report(h,base,table,plot,values,old_rows,extra,frames,ref,v)


def edges(h,request,protocol):
    h.put('supplement',request)
    h.plan([step('edges','edge','仅重算新边缘的 25 个解区间，保留原横轴比较。',['supplement'])],
          '图6存在整格偏移迹象，检验各坐标独立移一格。原数据不作覆盖。',
          cost='单核 25 个本征值',evidence=dict(original=digest(protocol['trigger'])))
    t=h.claim()
    answered=[]
    for i,j,case in h.resolve(t)['supplement']['points']:
        system=assemble(case,16)
        zero=signature(system,0,lower=True)
        r=certify(system,1,radius='1e-10')
        if not r['certified'] or '-' in zero:
            raise ArithmeticError('edge test inconclusive')
        answered.append(dict(i=i,j=j,zero=zero,**r))
    record(h,t,response(answered,'与原 6A 一致的有理上下界，只加外侧两条边。','lambda',
                hypothesis='双轴各向上校正一格可信时整张图应与重建模型相容。',
                gaps=['基于初次残差提出。标尺须独立检验。']),['python',*sys.orig_argv[1:]],0)


def report(h,base,table,plot,values,old_rows,extra,frames,ref,v):
    profiles=[(f'6{a}{b}',i,j,*values[i-10*a,j-10*b])
          for a in range(2) for b in range(2) for i,j,*_ in old_rows]
    rows=comparison(ref,frames,profiles)
    for r in rows:
        a,b=map(int,r['profile'][1:])
        r['used_KRL']=str(D(r['x'])*10**a)
        r['used_KTL']=str(D(r['y'])*10**b)
        r['new_point']=r['i']-10*a<0 or r['j']-10*b<0
    # Table 8 first row is KRL=0, KTL=1, KRR=1. Approach as KRL decreases.
    with (table/'comparison.csv').open(encoding='utf-8-sig') as f:
        record8,=[z for z in csv.DictReader(f) if z['task']=='t8g01_primary' and z['mode']=='1']
    if read(table/'summary.json')['comparison']!=digest(table/'comparison.csv'):
        raise ValueError('table 8 results changed')
    limit=[dict(KRL=str(D(10)**(6-i//10)),KTL=1,lo=values[i,60][0],hi=values[i,60][1],
                delta_lo=str(D(values[i,60][0])-D(record8['hi'])),
                delta_hi=str(D(values[i,60][1])-D(record8['lo']))) for i in range(70,111,10)]
    output=h.base/'comparison.csv'
    export_csv(output,rows)
    stats=statistics(rows)
    write(h.base/'summary.json',dict(at=now(),run=h.meta['run'],script=digest(__file__),stats=stats,
         mapping='6ab：a=1 表示 KRL 乘10，b=1 表示 KTL 乘10。x、y 沿用原名义值，used_KRL、used_KTL 是实算坐标。',
         origin=dict(path=base.as_posix(),sha256=v['evidence']['raw_sha256'],count=len(old_rows)),
         extra=len(extra),first_row=record8,KRL_limit=limit,table8=digest(table/'comparison.csv'),
         plot=digest(plot/'calibration.json'),comparison=digest(output),checks=h.verify()))
    print(stats,limit[-1])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base',type=Path,default='runs/P01/mesh01')
    p.add_argument('--table',type=Path,default='runs/P01/ritz01')
    p.add_argument('--plot',type=Path,default='runs/P01/figures/reading01')
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--run')
    mode.add_argument('--resume')
    a=p.parse_args()
    with (Hatchery(a.resume) if a.resume else Hatchery.create('runs','P01',a.run,'FIG6')) as h:
        undertake(h,a.base,a.table,a.plot)
