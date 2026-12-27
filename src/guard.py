"""Stop a single-center expansion only after checking an Omega error window.

Inputs are physical parameters, no reference frequencies. No coefficient
past the reported stopping order is generated.
"""
import argparse
from fractions import Fraction as Q
from collections import Counter
from hashlib import sha256
import sys
from uuid import uuid4
from .dispatch import read,digest,now,write,identifier
from .tabledata import ROOT
from .hatchery import canonical
from .ledger import require
from . import replay_inputs
from . import ritz,band
from .taylor import Expansion,lin,prod
from .late import local_model
from .isolation import isolate,bounds,distance
from .digitize import export_csv

PLAN='inputs/CHANGE_guard.json'
DRAW='inputs/CHANGE_draw.json'
CASES='inputs/CHANGE_predict.json'
UNDECIDED='unknown'


def models(plan,draw,cases):
    base=plan['models'][0]['params']
    saved=cases['models']
    require(plan['at']<draw['at']==cases['at'] and len(saved)==len(draw['masses'])==8,'incorrect sample')
    for i,text in enumerate(draw['masses']):
        v=Q(text)*10000
        label='sample'+str(i+1)
        require(v.denominator==1 and v!=6000 and 5000+250*i<=v<5250+250*i and
                canonical(saved[label])==canonical(dict(base,bodyL=[text,0,0])),'different blind model')
    return {**{'known_'+q['variant']:q['params'] for q in plan['models']},**saved}


def series(params,last,reverse=True):
    local,ratio=local_model(params,reverse)
    m=Expansion(local)
    cols=m.columns(3)
    rows=[(Q(0),)]*4
    for p in range(last+1):
        if p>=4:
            for c in cols:
                c.append(m.next(c))
        add=m.end(p,cols[0][p])+m.end(p,cols[1][p])
        rows=[lin((1,v),(1,w)) for v,w in zip(rows,add,strict=True)]
        if p<3:
            continue
        ma,va,mb,vb=rows
        det=lin((1,prod(ma,vb)),(-1,prod(mb,va)))
        yield p,tuple(a/ratio**(2*i) for i,a in enumerate(det))


def certify(pair,eps,k,levels,get):
    a,b=pair
    require(0<eps<a<=b and b-a<2*eps and k>0,'invalid candidate')
    trace=[]
    for n in levels:
        system=get(n)
        checks=[]
        trace.append(dict(cut=n,queries=checks))
        def count(x,upper):
            # lower=True uses the infinite tail majorization of the negative count.
            row=dict(omega=str(x),count_bound='upper' if upper else 'lower')
            checks.append(row)
            try:
                pivots=ritz.signature(system,x,unit='Omega',lower=upper)
                row.update(pivots=pivots,negative=pivots.count('-'))
                return row['negative']
            except ArithmeticError as exc:
                row.update(inconclusive=str(exc))
                return None
        lower=count(b-eps,True)
        upper=count(a+eps,False)
        if lower is not None and lower<k and upper is not None and upper>=k:
            return 'pass',trace
        left=count(a-eps,False)
        if left is not None and left>=k:
            return 'too_high',trace
        right=count(b+eps,True)
        if right is not None and right<k:
            return 'too_low',trace
    return UNDECIDED,trace


def calculate(params,cfg):
    require(cfg['unit']=='Omega' and cfg['direction']=='right' and cfg['orders'][0]==3,'unexpected units')
    stability=band.stability(params)
    k=cfg['mode']
    eps=Q(cfg['epsilon'])
    last=cfg['orders'][1]
    assembled={}
    def get(n):
        if n not in assembled:
            assembled[n]=ritz.assemble(params,n)
        return assembled[n]
    previous=None
    history=[]
    candidates=[]
    consecutive=0
    accepted=None
    for p,det in series(params,last):
        tag=sha256(','.join(map(str,det)).encode('ascii')).hexdigest()
        error=None
        try:
            roots=isolate(det,k,bits=48,horizon=20)
            if any(a[1]>=b[0] for a,b in zip(roots,roots[1:])):
                raise ArithmeticError('indeterminate rank')
        except ArithmeticError as exc:
            roots=[]
            error=str(exc)
        value=bounds(roots[k-1],'Omega') if len(roots)>=k else None
        delta=distance(value,previous) if value and previous else None
        consecutive=consecutive+1 if delta and delta[1]<=eps else 0
        previous=value
        row=dict(p=p,poly=tag,z=[[str(x) for x in r] for r in roots],error=error,
                 value=list(map(str,value)) if value else None,steps=consecutive,
                 change=list(map(str,delta)) if delta else None)
        history.append(row)
        if consecutive>=3:
            result,proof=certify(value,eps,k,cfg['levels'],get)
            candidates.append(dict(p=p,value=row['value'],result=result,checks=proof))
            if result=='pass':
                accepted=p
                break
    first=candidates[0]['p'] if candidates else None
    return dict(params=params,stability=stability,history=history,candidates=candidates,first=first,accepted=accepted,
         extra=accepted-first if accepted else None,cuts=list(assembled),
         queries=sum(len(t['queries']) for c in candidates for t in c['checks']))


def run(out):
    inputs=replay_inputs.load(ROOT,'guard',PLAN)
    plan=inputs[PLAN]
    draw=inputs[DRAW]
    # Check the protocol and sampled models. No stored comparison value is passed to calculate.
    require(draw['protocol']==digest(ROOT/PLAN) and draw['models']==digest(ROOT/CASES),'changed draw')
    cohort=models(plan,draw,inputs[CASES])
    config={k:plan[k] for k in ('unit','direction','orders','mode','epsilon','levels')}
    out.mkdir(parents=True,exist_ok=False)
    files='guard replay_inputs band late ritz taylor isolation digitize dispatch ledger hatchery'.split()
    write(out/'order.json',dict(at=now(),protocol=digest(ROOT/PLAN),draw=digest(ROOT/DRAW),replay=replay_inputs.MANIFESTS['guard'],
        argv=[sys.executable,*sys.orig_argv[1:]],source={k+'.py':digest(ROOT/'src'/(k+'.py')) for k in files}))
    results=[]
    for label,model in cohort.items():
        data=calculate(model,config)
        write(out/(label+'.json'),data)
        summary=dict(label=label,mu=str(model['bodyL'][0]),**{k:data[k] for k in ('first','accepted','extra','queries')},
                     decisions=' '.join(c['result'] for c in data['candidates']))
        results.append(summary)
        print(label,summary,flush=True)
    export_csv(out/'comparison.csv',results)
    count=Counter(r['decisions'].split()[0] if r['decisions'] else 'no_candidate' for r in results)
    summary=dict(at=now(),exit_code=0,results=results,initial=dict(count),
                 accepted=sum(r['accepted'] is not None for r in results),
                 hashes={p.name:digest(p) for p in out.iterdir() if p.is_file()})
    write(out/'summary.json',summary)
    return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',type=identifier)
    args=parser.parse_args()
    run(ROOT/'runs'/'P01'/(args.run or 'guard-'+uuid4().hex[:10]))
