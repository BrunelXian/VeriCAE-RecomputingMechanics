"""Falsifiable large-support sensitivity test. No updated primary verdicts."""
from copy import deepcopy
from pathlib import Path
from decimal import Decimal as D
import sys
import argparse
import csv
import time
from uuid import uuid4
from .tabledata import ROOT,groups,targets
from .study import Hatchery,step,work
from .dispatch import now,read,write,digest
from .digitize import export_csv

CONFIG={'both':(10**9,10**9),'soft':(10**8,10**8),'hard':(10**10,10**10),
        'trans':(10**9,'fixed'),'rot':('fixed',10**9)}


def substitute(g,v):
    c=deepcopy(g)
    for side in ('left','right'):
        c['params'][side]=[k if r=='fixed' else r for k,r in zip(CONFIG[v],g['params'][side],strict=True)]
    c['variant']=v
    return c


def name(g):
    return 'p%dg%02d_%s'%(g['table'],g['group'],g['variant'])


def campaign():
    for g in groups():
        if g['table']<=2:
            yield g
        for variant in CONFIG if g['table']==5 else ('both',):
            m=substitute(g,variant)
            if m['params']!=g['params']:
                yield m


def create(root,run):
    h=Hatchery.create(root,'P01',run,'PEN')
    try:
        orders=[]
        for m in campaign():
            t=name(m)
            h.put('m_'+t,m)
            orders.append(step(t,'ritz','指定支承敏感性试算 '+t,['m_'+t]))
        h.plan(orders,'先冻结容差、有限支承大小和对照。按工况独立求解，不回写理想约束。',cost='单进程，每组3至5根。')
        write(h.base/'protocol.json',read(ROOT/'inputs/PEN.json'))
        return h
    except BaseException:
        h.close()
        raise


def collect(h,prior):
    original=prior/'comparison.csv'
    if digest(original)!=read(prior/'summary.json')['comparison']:
        raise ValueError('primary baseline changed')
    data={}
    with original.open(encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            if row['variant']=='primary':
                key=(int(row['table']),int(row['group']),int(row['mode']),'primary')
                if row['certified']!='True':
                    raise ValueError('invalid primary')
                data[key]=(D(row['lo']),D(row['hi']))
    for m in campaign():
        r=h.result(name(m))
        if r['status']!='done' or r['values']['inputs']!=m['params']:
            raise ValueError('failed or changed input '+name(m))
        for mode in r['values']['trials'][-1]['roots']:
            if not mode['certified'] or mode['unit']!=m['unit']:
                raise ValueError('uncertified candidate')
            data[m['table'],m['group'],mode['mode'],m['variant']]=(D(mode['lo']),D(mode['hi']))
    records=[]
    tol=D('5e-7')
    def compare(lo,hi,r):
        if lo>=r-tol and hi<=r+tol:
            return 'support'
        if lo>r+tol or hi<r-tol:
            return 'difference'
        return 'unresolved'
    for (t,g,m),v in sorted(targets().items()):
        ref=D(v)
        a,b=data[t,g,m,'primary']
        before=(a+b)/2
        for variant in CONFIG if t==5 else ('both',):
            active=(t,g,m,variant) in data
            lo,hi=data.get((t,g,m,variant),(a,b))
            after=(lo+hi)/2
            records.append(dict(table=t,group=g,mode=m,variant=variant,changed=active,printed=v,
                    unit='Omega' if t==5 else 'lambda',primary_lo=str(a),primary_hi=str(b),
                    primary_error=str(before-ref),initial=compare(a,b,ref),lo=str(lo),hi=str(hi),
                    error=str(after-ref),verdict=compare(lo,hi,ref),delta=str(after-before),
                    direction='reused' if not active else 'decrease' if hi<a else 'increase' if lo>b else 'overlap'))
    return records


def summarize(records):
    stats=[]
    for t,variant in sorted({(r['table'],r['variant']) for r in records}):
        part=[r for r in records if r['table']==t and r['variant']==variant]
        stats.append(dict(table=t,variant=variant,count=len(part),changed=sum(x['changed'] for x in part),
            previous=sum(x['initial']=='support' for x in part),supported=sum(x['verdict']=='support' for x in part),
            gained=sum(x['initial']!='support' and x['verdict']=='support' for x in part),
            lost=sum(x['initial']=='support' and x['verdict']!='support' for x in part),
            unresolved=sum(x['verdict']=='unresolved' for x in part),
            increased=sum(x['direction']=='increase' for x in part),
            max_before=str(max(abs(D(x['primary_error'])) for x in part)),
            max_after=str(max(abs(D(x['error'])) for x in part))))
    return stats


def run(h,prior,seconds):
    start=time.perf_counter()
    for k,m in enumerate(campaign(),1):
        key=name(m)
        if h._status()[key]=='done':
            continue
        if time.perf_counter()-start>=seconds:
            print('paused before',key,flush=True)
            return 0
        if k%12==1:
            print(now(),k,key,flush=True)
        work(h,h.claim(key))
        if h.result(key)['status']!='done':
            print(key,h.result(key)['anomalies'])
            return 1
    data=collect(h,prior)
    stats=summarize(data)
    print([(r['table'],r['variant'],r['previous'],r['supported'],r['max_after']) for r in stats])
    prior_csv=prior/'comparison.csv'
    out=h.base/'comparison.csv'
    export_csv(out,data)
    write(h.base/'summary.json',dict(at=now(),stats=stats,protocol=digest(h.base/'protocol.json'),
            original=digest(prior_csv),comparison=digest(out),cpu=time.process_time(),
            wall=time.perf_counter()-start,argv=sys.orig_argv,checks=h.verify()))
    return 0


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',default='runs')
    p.add_argument('--run')
    p.add_argument('--resume')
    p.add_argument('--prior',type=Path,default='runs/P01/ritz01')
    p.add_argument('--seconds',type=int,default=600)
    a=p.parse_args()
    with (Hatchery(a.resume) if a.resume else create(a.root,a.run or 'pen-'+uuid4().hex[:10])) as h:
        print(h.base,flush=True)
        raise SystemExit(run(h,a.prior,a.seconds))
