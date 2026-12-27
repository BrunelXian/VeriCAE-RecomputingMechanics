"""Follow the adaptive evidence back to physical inputs and compare after the run."""
import argparse
from collections import Counter
from csv import DictReader
from fractions import Fraction as Q
from hashlib import sha256
from io import StringIO
import sys
from pathlib import Path
from uuid import uuid4
from . import adaptive,band,guard,screen
from .ordercheck import EPS,ROOT
from .dispatch import now,digest,read,write,identifier
from .ledger import require
from . import replay_inputs
from .hatchery import Hatchery,canonical
from .digitize import export_csv
from .isolation import bounds,distance

P='runs/P01/'
REF='inputs/reference/penalty.csv'
BLIND='inputs/reference/bounds.json'
STREAK='inputs/reference/streak.json'


def reference(body):
    data=body(REF)
    require(sha256(data).hexdigest()=='3634851441659238fa13678d463592fc63a5f24d8ad140d3fe6cefe5c4d3a07c',
            'reference calculation file changed')
    refs={}
    for r in DictReader(StringIO(data.decode('utf-8-sig'))):
        if r['variant']!='both':
            continue
        entry=int(r['table']),int(r['group']),int(r['mode'])
        for variant,prefix in (('primary','primary_'),('both','')):
            refs[entry+(variant,)]=(Q(r[prefix+'lo']),Q(r[prefix+'hi']))
    return refs


def check_counts(obs,k,proof,levels):
    """Replay the window test from signed pivots. Numerical replay is a separate path."""
    a,b=obs
    require(EPS<a<=b and b-a<2*EPS and proof,'invalid frequency range')
    verdict='unknown'
    for n,step in enumerate(proof):
        require(verdict=='unknown' and step['cut']==levels[n],'changed refinement')
        queries=list(step['queries'])
        def count(x,side):
            q=queries.pop(0)
            require(x==Q(q['omega']) and q['count_bound']==side,'wrong endpoint or orientation')
            if 'inconclusive' in q:
                require('negative' not in q and 'pivots' not in q,'ambiguous signature')
                return None
            piv=q['pivots']
            require(piv and set(piv)<={'+','-'} and piv.count('-')==q['negative'],'incorrect inertia')
            return q['negative']
        low=count(b-EPS,'upper')
        high=count(a+EPS,'lower')
        if low is not None and high is not None and low<k<=high:
            verdict='pass'
        else:
            over=count(a-EPS,'lower')
            if over is not None and over>=k:
                verdict='too_high'
            else:
                under=count(b+EPS,'upper')
                if under is not None and under<k:
                    verdict='too_low'
        require(not queries,'unexpected count')
    require(verdict!='unknown' or len(proof)==len(levels),'early exit without decision')
    return verdict


def check_values(data,model,rule,ranks,reverse):
    require(canonical(data['model'])==canonical(model) and canonical(data['rule'])==canonical(rule)
            and ranks==data['targets'] and data['reverse'] is reverse and
            data['stability']==band.stability(model['params']),'wrong adaptive assignment')
    queue=list(ranks)
    previous={}
    chosen={}
    tests=iter(data['tests'])
    rows=data['records']
    require(rows and rows[-1][0]==data['last']<=rule['orders'][1],'bad truncation limit')
    for n,(p,poly,z,problem) in enumerate(rows,rule['orders'][0]):
        require(p==n and queue and len(z)<=max(queue) and (not problem or not z),'unexpected order or missing data')
        roots=[tuple(map(Q,v)) for v in z]
        require(all(0<=x<=y<=2**rule['horizon'] and y-x<=Q(1,1<<rule['bits']) for x,y in roots)
                and all(u[1]<v[0] for u,v in zip(roots,roots[1:])),'invalid root isolation or order')
        for k in list(queue):
            val=bounds(roots[k-1],'Omega') if k<=len(roots) else None
            prev=previous.get(k)
            previous[k]=val
            if not prev or not val:
                continue
            delta=distance(val,prev)
            if delta[1]>EPS:
                continue
            sample=next(tests,None)
            expected=dict(p=p,rank=k,omega=list(map(str,val)),step=list(map(str,delta)))
            require(sample and all(sample[t]==v for t,v in expected.items()) and
                    check_counts(val,k,sample['proof'],rule['levels'])==sample['status'],'invalid admission record')
            if sample['status']=='pass':
                chosen[str(k)]=expected
                queue.remove(k)
    require(not next(tests,None) and data['missing']==queue and chosen==data['chosen']
            and (not queue or data['last']==rule['orders'][1]),'incomplete rank selection')
    return chosen


def compare(state,folder,load,body,deep=False):
    cfg,design=adaptive.fixed_inputs(body)
    models={k.split('/')[1]:v for k,v in design.items() if k.startswith('orders01/')}
    require(Q(cfg['epsilon'])==EPS and state['paper']=='P01' and state['claim']=='adaptive','wrong scope')
    rule={k:cfg[k] for k in ('orders','bits','horizon','unit','epsilon','levels')}
    get=lambda rel:load(folder+rel)
    value=lambda k:get(state['inputs'][k]['path'])
    require(value('method')==rule and all(canonical(value('model_'+k))==canonical(m) for k,m in models.items()),
            'study parameters changed since the initial request')
    refs=reference(body)
    current={a['task']:a for a in state['attempts'] if not a['obsolete'] and a['artifact']}
    final=[]
    counts=Counter()
    failed=[]
    handled=set()
    for name,model in sorted(models.items()):
        ranks=list(range(1,model['modes']+1))
        for reverse in (False,True):
            if not ranks:
                break
            key=('right_' if reverse else '')+name
            a=current[key]
            delivery=get(a['artifact'])['delivery']
            data=delivery['values']
            chosen=check_values(data,model,rule,ranks,reverse)
            ticket=get(a['ticket'])
            if deep:
                adaptive.check(ticket['kind'],[get(t['path']) for t in ticket['inputs']],delivery)
            require((delivery['status']=='failed')==bool(data['missing']),'wrong failure status')
            if reverse:
                parent=current[name]
                require(ticket['decision']['observation']==ranks and ticket['inputs']==[dict(task=name,
                   version=parent['seq'],sha256=parent['digest'],path=parent['artifact'])],'wrong intervention')
            else:
                require([i['name'] for i in ticket['inputs']]==['model_'+key,'method'],'unexpected reference input')
            handled.add(key)
            counts.update(c['status'] for c in data['tests'])
            if data['missing']:
                failed.append(key)
            for j,obs in chosen.items():
                k=int(j)
                ref=refs[model['table'],model['group'],k,model['variant']]
                if model['unit']=='lambda':
                    ref=tuple(v*v for v in ref)
                verdict=screen.classify(tuple(map(Q,obs['omega'])),ref)
                final.append(dict(model=name,table=model['table'],group=model['group'],rank=k,task=key,
                           side='right' if reverse else 'left',p=obs['p'],omega_lo=obs['omega'][0],
                           omega_hi=obs['omega'][1],reference_lo=str(ref[0]),reference_hi=str(ref[1]),
                           lower_error=str(verdict[2]),upper_error=str(verdict[3]),comparison=verdict[1]))
            ranks=data['missing']
        require(not ranks,'uncovered physical ranks '+name)
    require(handled==set(current) and all(s in ('done','failed','skipped') for s in state['status'].values()),
            'not all issued tasks accounted for')
    result=dict(models=len(models),ranks=len(final),attempts=len(state['attempts']),initial_failures=failed,
                decisions=dict(counts),sides=dict(Counter(v['side'] for v in final)),
                comparison=dict(Counter(v['comparison'] for v in final)),last=max(v['p'] for v in final),
                worst=max(final,key=lambda v:Q(v['upper_error'])))
    return final,result


def holdout(folder):
    inputs=replay_inputs.load(ROOT,'holdout',guard.PLAN)
    load=inputs.__getitem__
    variants=load(STREAK)
    blind=load(BLIND)
    out=[]
    plan=load(guard.PLAN)
    for label,model in guard.models(plan,load(guard.DRAW),load(guard.CASES)).items():
        raw=guard.calculate(model,plan)
        write(folder/'holdout'/(label+'.json'),raw)
        require(canonical(model)==canonical(raw['params']),'different holdout')
        if label.startswith('known_'):
            control=variants[label[6:]]
            ref=tuple(map(Q,control['continuum'][1]['omega']))
            stop=control['stop']
            require(stop['p']==raw['first'] and distance(tuple(map(Q,raw['candidates'][0]['value'])),
                    (Q(stop['omega2_lo']),Q(stop['omega2_hi'])))[0]==0,'different first stop')
        else:
            ref=tuple(map(Q,blind[label]))
            require(ref[1]-ref[0]==Q(1,10**18),'different precision of external answer')
        for test in raw['candidates']:
            obs=tuple(map(Q,test['value']))
            rel,status,lo,hi=screen.classify(obs,ref)
            require(check_counts(obs,2,test['checks'],plan['levels'])==test['result'],'wrong holdout count')
            out.append(dict(label=label,mu=model['bodyL'][0],p=test['p'],decision=test['result'],
                   verdict=status,side=rel,lower_error=str(lo),upper_error=str(hi),
                   reference_lo=str(ref[0]),reference_hi=str(ref[1])))
    return out


def disposition(summary):
    counts=summary['comparison']
    require(summary['ranks']>0 and sum(counts.values())==summary['ranks']
            and all(type(n) is int and n>0 for n in counts.values())
            and set(counts)<={'compatible','different','unresolved'},'incomplete comparison')
    if counts.get('different'):
        return 'different',1
    if counts.get('unresolved'):
        return 'unresolved',3
    return 'compatible',0


def run(folder,out,deep):
    start=now()
    versions=lambda:{k+'.py':digest(ROOT/'src'/(k+'.py')) for k in sorted(set(adaptive.SRC+['adaptive_check','screen']))}
    version=versions()
    folder=folder.resolve(strict=True)
    name=folder.relative_to(ROOT).as_posix()+'/'
    load=lambda k:read(ROOT/k)
    body=lambda k:(ROOT/k).read_bytes()
    with Hatchery(folder) as h:
        state=h.snapshot()
        require(not h.verify(state),'damaged adaptive evidence')
        rows,summary=compare(state,name,load,body,deep)
    out.mkdir(parents=True,exist_ok=False)
    results=holdout(out)
    require(version==versions(),'source changed during adaptive verification')
    write(out/'order.json',dict(at=start,argv=[sys.executable,*sys.orig_argv[1:]],
          source=version,
          inputs={k:digest(ROOT/k) for k in [name+'order.json',adaptive.PLAN,REF,STREAK,BLIND,guard.PLAN,guard.DRAW,guard.CASES,'inputs/replay/holdout.json']},
          attempts={a['task']:a['digest'] for a in state['attempts'] if a['artifact'] and not a['obsolete']}))
    export_csv(out/'comparison.csv',rows)
    export_csv(out/'new.csv',results)
    holdout_hashes={p.name:digest(p) for p in sorted((out/'holdout').glob('*.json'))}
    write(out/'holdout-checks.json',holdout_hashes)
    status,code=disposition(summary)
    result=dict(at=now(),source_queue=folder.name,holdout_recomputed=True,exit_code=code,comparison_status=status,summary=summary,candidates=results,reconstructed=deep,
                hashes={f.name:digest(f) for f in out.iterdir() if f.is_file()})
    write(out/'summary.json',result)
    print(out,status,code,{k:v if k!='initial_failures' else len(v) for k,v in summary.items()})
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',type=identifier)
    parser.add_argument('--source',type=Path,required=True,help='fresh adaptive queue under runs/P01')
    parser.add_argument('--deep',action='store_true',help='also reconstruct every numerical job')
    args=parser.parse_args()
    result=run(args.source,ROOT/P/(args.run or 'certified-'+uuid4().hex[:10]),args.deep)
    raise SystemExit(result['exit_code'])
