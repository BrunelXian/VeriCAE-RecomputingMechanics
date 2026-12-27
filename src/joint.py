"""Finite-order stopping and a hypothesized common support stiffness.

All choices were proposed after seeing residual patterns. No prediction or
reverse attribution to the authors' implementation is intended.
"""
import argparse
from collections import Counter
from pathlib import Path
import sys
import time
from .dispatch import now,digest,read,write
from .degree import models,name
from .tabledata import ROOT,targets,n_for
from .hatchery import Hatchery
from .ordercheck import unpack,mid,ranges
from .isolation import verdict
from .digitize import export_csv

RULES=('first','two','three','four','return_first_of_three','together','last_unstable_plus_one')


def select(small,common,last):
    def consecutive(n):
        return min((i for i in small if all(i-k in small for k in range(1,n))),default=None)
    three=consecutive(3)
    # "last_unstable_plus_one" is retrospective and may change with the search horizon.
    terminal=1+max(set(range(3,last+1))-small,default=2) if last in small else None
    return dict(zip(RULES,(consecutive(1),consecutive(2),three,consecutive(4),
               None if three is None else three-2,min(common,default=None),terminal),strict=True))


def inspect(raw,variant,references,overlap):
    model=raw['model']
    t,g=model['table'],model['group']
    rank=[unpack(raw,k+1) for k in range(model['modes'])]
    small=[{p for p,r in d.items() if r['small']} for d in rank]
    common=set.intersection(*small)
    for k,d in enumerate(rank,1):
        printed=references[t,g,k]
        choices=select(small[k-1],common,raw['last'])
        selected={p for p in small[k-1] if verdict(d[p]['value'],printed)=='support'}
        if (t,variant,k) in overlap:
            overlap[t,variant,k]&=selected
        else:
            overlap[t,variant,k]=selected
        for rule,p in choices.items():
            item=d.get(p,{})
            decision=verdict(item['value'],printed) if item else 'missing'
            if decision=='unresolved':
                raise ArithmeticError('insufficient threshold resolution')
            confirmations=tuple(range(p,p+3)) if p and rule=='return_first_of_three' else ()
            yield dict(table=t,variant=variant,group=g,rank=k,unit=model['unit'],rule=rule,
                 p=p,n_if_terms=p+1 if p is not None else None,printed=printed,observed=mid(item.get('value')),
                 decision=decision,lo=str(item.get('value',[''])[0]),hi=str(item.get('value',['',''])[1]),
                 delta=mid(item.get('delta')),unchanged=item.get('unchanged',''),
                 confirmations=' '.join(mid(d[i]['delta']) for i in confirmations),
                 later_violation=bool(p is not None and any(j not in small[k-1] for j in range(p+1,raw['last']+1))),
                 n_column=' '.join(str(x) for x in n_for(t,g)),task=name(model))


def check(campaign,streams,sha):
    """Require identical decisions at all overlapping pre-existing rules."""
    import csv
    old=campaign/'stats/stopping.csv'
    if digest(old)!=sha:
        raise ValueError('changed prior comparison')
    with old.open(encoding='utf-8-sig',newline='') as f:
        expected={(int(r['table']),r['variant'],int(r['group']),int(r['mode']),r['rule']):(r['p'],r['decision'])
            for r in csv.DictReader(f) if r['rule'] in ('first','three','together')}
    actual={(r['table'],r['variant'],r['group'],r['rank'],r['rule']):(str(r['p'] or ''),r['decision'])
            for r in streams if r['rule'] in ('first','three','together')}
    if actual!=expected:
        raise ValueError('inconsistent legacy stop decisions')
    return len(actual)


def scan(campaign):
    order=read(campaign/'order.json')
    if order['end']!=128:
        raise ValueError('different truncation horizon')
    refs=targets()
    overlap={}
    records=[]
    with Hatchery(campaign) as h:
        if h.verify() or set(h._status().values())!={'done'}:
            raise ValueError('require verified raw results')
        for g in models(order['tables'],order['which']):
            d=h.result(name(g))['values']
            if g!=d['model'] or d['first']!=3 or d['last']!=128 or d['notes']:
                raise ValueError('check unresolved input '+name(g))
            variants=[g['variant']]
            if g['variant']=='primary' and not any('fixed' in g['params'][j] for j in ('left','right')):
                variants.append('both')
            for v in variants:
                records.extend(inspect(d,v,refs,overlap))
    if len(records)!=315*2*len(RULES):
        raise ValueError('missing records')
    matched=check(campaign,records,read(campaign/'stats/summary.json')['hashes']['stopping.csv'])
    return records,overlap,matched


def main(campaign,dest):
    start=now()
    cpu=time.process_time()
    dest.mkdir(parents=True,exist_ok=False)
    sources=['joint','ordercheck','tabledata','isolation','hatchery','ledger','digitize','dispatch','degree']
    write(dest/'order.json',dict(at=start,protocol=read(ROOT/'inputs/JOINT.json'),argv=[sys.executable,*sys.orig_argv[1:]],
        source={k+'.py':digest(ROOT/'src'/(k+'.py')) for k in sources},
        prior_order=digest(campaign/'order.json'),prior_stats=digest(campaign/'stats/summary.json')))
    records,overlap,matched=scan(campaign)
    common=[dict(table=t,variant=v,rank=k,simultaneous=ranges(x),count=len(x))
            for (t,v,k),x in sorted(overlap.items())]
    totals=[]
    for t in range(1,10):
        for v in ('primary','both'):
            sub=[r for r in records if r['table']==t and r['variant']==v]
            for rule in RULES:
                rows=[r for r in sub if r['rule']==rule]
                counts=Counter(r['decision'] for r in rows)
                totals.append(dict(table=t,variant=v,rule=rule,total=len(rows),hit=counts['support'],
                   miss=counts['difference'],missing=counts['missing'],later_violations=sum(r['later_violation'] for r in rows)))
            print(t,v,len(rows),*[r['hit'] for r in totals[-len(RULES):]])
    for fname,items in [('all',records),('common',common),('rules',totals),('table5',[
            r for r in records if r['table']==5 and r['variant']=='both' and r['rule']=='return_first_of_three'])]:
        export_csv(dest/(fname+'.csv'),items)
    write(dest/'summary.json',dict(start=start,end=now(),exit_code=0,cpu=time.process_time()-cpu,
         cases=len(records),confirmed_decisions=matched,rules=RULES,totals=totals,
         hashes={p.name:digest(p) for p in dest.iterdir()}))


if __name__=='__main__':
    q=argparse.ArgumentParser(description=__doc__)
    q.add_argument('--campaign',type=Path,default=ROOT/'runs/P01/orders01')
    q.add_argument('--save',type=Path,required=True)
    a=q.parse_args()
    main(a.campaign,a.save)
