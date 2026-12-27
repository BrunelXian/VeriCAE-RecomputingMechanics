"""Stress-test stopping decisions without a printed target as an input to the solver."""
from collections import defaultdict
from fractions import Fraction as Q
from pathlib import Path
from uuid import uuid4
import argparse
import sys
import time
from . import degree,ritz
from .cases import model
from .digitize import export_csv
from .dispatch import now,digest,read,write
from .lag_transfer import choose
from .isolation import distance
from .ledger import require
from . import replay_inputs
from .ordercheck import unpack,mid
from .display import confirmed
from .tabledata import ROOT

TOL=Q(5,10**7)
SOURCES='probe_lag replay_inputs display degree isolation ritz cases taylor lag_transfer ordercheck digitize dispatch ledger'.split()


def stop(data,rule,eps):
    if rule in ('lag3','lag4','one'):
        k=1 if rule=='one' else int(rule[-1])
        t=choose(data,k,eps)
        return (t,t if k==1 else t-k) if t is not None else (None,None)
    require(rule in ('cycle2','change2','change3'),'unknown stopping criterion')
    count=0
    k=int(rule[-1])
    for p in range(3,max(data,default=2)+1):
        if p not in data:
            count=0
            continue
        if rule=='cycle2':
            if p%4!=3:
                continue
            if any(i not in data for i in range(p-4,p)):
                count=0
                continue
            d=distance(data[p]['omega'],data[p-4]['omega'])
        else:
            if data[p]['unchanged']:
                continue
            d=data[p]['delta']
        require(d is None or d[0]>eps or d[1]<=eps,'threshold is unresolved')
        count=count+1 if d and d[1]<=eps else 0
        if count==k:
            return p,p
    return None,None


def printed(interval):
    digits=[round(v*10**6) for v in interval]
    require(digits[0]==digits[1],'six-digit rounding undecided')
    x=digits[0]
    return f'{x//10**6}.{x%10**6:06d}'


def solve(item,config,deadline):
    params=model(left=('fixed','fixed'),bodyR=(item['mu'],item['gamma'],0))
    entry=dict(modes=config['modes'],unit='lambda',params=params)
    scan=degree.evaluate(dict(model=entry,end=config['end'],bits=config['bits'],
                         horizon=config['horizon']),deadline)
    require(not scan['notes'],'unresolved truncation')
    weak=ritz.solve_case(params,config['modes'],levels=(16,24,36,48),radius='1e-14')
    require(all(w['certified'] for w in weak['trials'][-1]['roots']),'weak form bracket unavailable')
    return dict(input=item,scan=scan,weak=weak)


def compare(raw,config,*,legacy=False):
    show=mid if legacy else confirmed
    for rank,r in enumerate(raw['weak']['trials'][-1]['roots'],1):
        require(rank==r['mode'] and r['certified'],'wrong ordinal')
        data=unpack(raw['scan'],rank)
        continuous=Q(r['lo']),Q(r['hi'])
        ref=printed(continuous)
        for scale in (5,6):
            eps=Q(1,10**scale)
            for rule in config['rules']:
                decision,out=stop(data,rule,eps)
                common=dict(**raw['input'],mode=rank,epsilon='1e-'+str(scale),rule=rule,
                            decision_p=decision,output_p=out,continuous=show(continuous),
                            continuous_six=ref,observed=None,printed=None,abs_error=None,
                            error_lower=None,error_upper=None,within=None,same_six=None,
                            later_spike=None,spike_delta=None)
                if out is None:
                    yield common
                    continue
                obs=data[out]['value']
                error=distance(obs,continuous)
                require(error[1]<=TOL or error[0]>TOL,'distance unresolved')
                after=next((p for p,e in data.items()
                        if p>decision and e['delta'] and e['delta'][0]>eps),None)
                common.update(observed=show(obs),printed=printed(obs),abs_error=show(error),
                        error_lower=str(error[0]),error_upper=str(error[1]),within=error[1]<=TOL,
                        same_six=ref==printed(obs),later_spike=after,
                        spike_delta=show(data[after]['delta']) if after else None)
                yield common


def scores(rows):
    groups=defaultdict(list)
    for r in rows:
        groups[r['origin'],r['epsilon'],r['rule']].append(r)
        groups['all',r['epsilon'],r['rule']].append(r)
    for (origin,eps,rule),values in sorted(groups.items()):
        stopped=[r for r in values if r['output_p']]
        worst=max(stopped,key=lambda r:Q(r['error_lower']),default=None)
        yield dict(cohort=origin,epsilon=eps,rule=rule,total=len(values),stopped=len(stopped),
            within=sum(r['within'] for r in stopped),same_six=sum(r['same_six'] for r in stopped),
            later_spike=sum(bool(r['later_spike']) for r in stopped),
            max_error=worst['abs_error'] if worst else None,
            location=worst['label']+'#'+str(worst['mode']) if worst else None,
            mean_decision=sum(r['decision_p'] for r in stopped)/len(stopped) if stopped else None)


def run(out,seconds):
    protocol=ROOT/'inputs/C2_probe.json'
    name=protocol.relative_to(ROOT).as_posix()
    config=replay_inputs.load(ROOT,'probe_lag',name)[name]
    out.mkdir(parents=True,exist_ok=False)
    write(out/'order.json',dict(at=now(),argv=[sys.executable,*sys.orig_argv[1:]],
            protocol=digest(protocol),replay=replay_inputs.MANIFESTS['probe_lag'],source={k+'.py':digest(ROOT/'src'/(k+'.py')) for k in SOURCES}))
    deadline=time.perf_counter()+seconds
    raw_names=[]
    rows=[]
    for i,item in enumerate(config['cases'],1):
        raw=solve(item,config,deadline)
        key=f'case-{i:02d}.json'
        write(out/key,raw)
        raw_names.append(key)
        rows.extend(compare(raw,config))
        if i%5==1:
            print(now(),i,item['label'],flush=True)
    scores_by_rule=list(scores(rows))
    export_csv(out/'results.csv',rows)
    export_csv(out/'scores.csv',scores_by_rule)
    diffs=[]
    pairs={}
    for r in rows:
        if r['rule'] in ('lag3','lag4'):
            pairs[r['label'],r['mode'],r['epsilon'],r['rule']]=r
    for (label,rank,eps,rule),a in pairs.items():
        if rule!='lag3':
            continue
        b=pairs[label,rank,eps,'lag4']
        if a['output_p']!=b['output_p']:
            diffs.append(dict(label=label,mode=rank,epsilon=eps,
                  k3_p=a['output_p'],k4_p=b['output_p'],k3=a['observed'],k4=b['observed'],
                  continuous=a['continuous'],different_six=a['printed']!=b['printed']))
    write(out/'differences.json',diffs)
    write(out/'summary.json',dict(at=now(),decisions=len(rows),models=len(raw_names),
        modes=config['modes']*len(raw_names),differences=len(diffs),
        hashes={n:digest(out/n) for n in ['order.json','results.csv','scores.csv','differences.json',*raw_names]}))
    print(out,'decisions',len(rows),'different',len(diffs))
    for r in scores_by_rule:
        if r['cohort']=='all':
            print(r['epsilon'],r['rule'],r['within'],r['same_six'],r['later_spike'],r['max_error'],r['location'])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--save',type=Path,default=ROOT/'runs'/('stop-probe-'+uuid4().hex[:10]))
    p.add_argument('--seconds',type=int,default=300)
    a=p.parse_args()
    run(a.save,a.seconds)
