"""B01 counterexamples to identification from end measurements. Known fault study.

The generator has access to truth. Host tickets must use only redacted readings.
The independent inverse model does not import this module or its FE solver.
"""
import argparse
from decimal import Decimal,localcontext,ROUND_HALF_EVEN
from fractions import Fraction as F
from math import comb
from pathlib import Path
from random import Random
import secrets
import sys
from .dispatch import now,read,write,digest
from .hatchery import Hatchery
from .study import response,record,step,seal
from .probe_beam import solve

ROOT=Path(__file__).resolve().parents[1]


def polynomial(a):
    poly=[F(1)]+[F(0)]*8
    if sum(abs(F(v)) for v in a.values())>F(9,10):
        raise ValueError('load direction not guaranteed')
    for mode,weight in a.items():
        j=int(mode)
        if not 4<=j<=8:
            raise ValueError('probe order out of range')
        for k in range(j+1):
            poly[k]+=F(weight)*(-1)**(j-k)*comb(j,k)*comb(j+k,k)
    return list(map(str,poly))


def experiments(params,seed):
    cases=[]
    def add(key,material=1,t=None,r=None,coeff=None):
        a={str(k):str(v) for k,v in (coeff or {}).items()}
        cases.append(dict(truth=key,weights=a,params=dict(params,E=str(F(params['E'])*F(material))),
             factors=polynomial(a),translation=t,rotation=r))
    add('nominal')
    add('material',material='5/6')
    add('translation',t='896')
    add('rotation',r='448000000')
    add('P4',coeff={4:'-3/5'})
    add('P5',coeff={5:'4/5'})
    add('P8',coeff={8:'-7/10'})
    # Stiffer material plus elastic root, with zero net tip error.
    add('balance',material='5/4',r='448000000',coeff={4:'1/5',6:'-1/4',8:'1/3'})
    add('mixed',material='8/7',t='2900',r='1300000000',
        coeff={4:'-1/8',5:'1/7',6:'1/5',7:'-2/9',8:'1/6'})
    Random(seed).shuffle(cases)
    return {f'v{i:02}':c for i,c in enumerate(cases,1)}


def solve_one(c,n=16):
    return solve(params=c['params'],n=n,factors=c['factors'],translation=c['translation'],rotation=c['rotation'])


def rounded(v,places):
    x=F(v)
    with localcontext() as ctx:
        ctx.prec=64
        return format((Decimal(x.numerator)/Decimal(x.denominator)).quantize(Decimal(1).scaleb(-places),
                       rounding=ROUND_HALF_EVEN),f'.{places}f')


def measurements(exact,channels):
    out={}
    for name in channels:
        if name in ('force','moment','tip'):
            out[name]=rounded(exact[name],7)
        else:
            if name[:1] not in ('w','t') or not name[1:].isdigit() or name!=name[0]+str(int(name[1:])):
                raise ValueError('bad probe channel')
            i=int(name[1:])
            if not 0<=i<=16:
                raise ValueError('outside beam')
            row=exact['displacements'][i]
            out[name]=rounded(row['w_mm'],7) if name[0]=='w' else rounded(row['theta_rad'],10)
    return out


def batch(base,channels):
    with Hatchery(base) as h:
        state=h.snapshot()
        ids=sorted(k for k in state['tasks'] if k.startswith('v') and k[1:].isdigit())
        if not ids or h.verify():
            raise ValueError('incomplete measurement campaign')
        return {k:measurements(h.result(k)['values']['exact'],channels) for k in ids}


def run(root,run,seed):
    spec=read(ROOT/'inputs/B01.json')
    rules=read(ROOT/'inputs/PROBE.json')
    p=spec['params']
    models=experiments(p,seed)
    with Hatchery.create(root,rules['paper'],run,rules['claim']) as h:
        h.put('protocol',rules)
        h.put('nominal',dict(paper=spec['paper'],claim=rules['claim'],params=p,units=spec['units'],
                            source='inputs/B01.json',source_claim=spec['claim'],sha256=digest(ROOT/'inputs/B01.json')))
        keys=[]
        for key,model in models.items():
            h.put('m_'+key,model)
            keys.append(step(key,'poly_beam','按给定 EI、弹性支承和载荷组装16单元，提交未舍入读数。',['m_'+key]))
        h.plan(keys,'只先计算各单独的已知故障或对照输入。对外仅提供规定的读数。',cost='每项一套有理数静力系统')
        write(h.base/'control/order.json',dict(start=now(),seed=seed,cases=models,argv=[sys.executable,*sys.orig_argv[1:]],
              source={k+'.py':digest(ROOT/'src'/(k+'.py')) for k in ('probe','probe_beam')}))
        write(h.base/'initial.json',h.snapshot())
        while t:=h.claim():
            model=h.resolve(t)['m_'+t['task']]
            values=solve_one(model)
            if any(values['residuals'].values()):
                raise ArithmeticError('equilibrium violation')
            record(h,t,response(values,'有理数积分、三次 Hermite 组装、带状消元',spec['units'],
                   hypothesis='同位置解析积分值与有限元节点应相等。',next_action='隐藏参数，仅交读数。'),
                   [sys.executable,*sys.orig_argv[1:]],0)
        if h.verify():
            raise ValueError('measurement evidence failed')
        write(h.base/'measurement_stage.json',dict(at=now(),snapshot=seal(h),tasks=len(keys)))
        return h.base


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=ROOT/'runs')
    parser.add_argument('--run',required=True)
    parser.add_argument('--seed',type=int)
    args=parser.parse_args()
    base=run(args.root,args.run,secrets.randbits(48) if args.seed is None else args.seed)
    write(base/'visible/first.json',dict(at=now(),units=dict(force='N',moment='N mm',tip='mm'),
          observations=batch(base,('force','moment','tip'))))
    print(base,len(read(base/'visible/first.json')['observations']))
