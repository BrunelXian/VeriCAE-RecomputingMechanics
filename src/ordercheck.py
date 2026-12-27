"""Post-process all finite orders without using reference data to choose a truncation."""
import argparse
from csv import DictReader
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path
from .tabledata import n_for,targets,ROOT
from .degree import name,models
from .dispatch import digest,now,read,write
from .isolation import distance,verdict,bounds
from .hatchery import Hatchery
from .digitize import export_csv

EPS=Q(1,10**6)


def ranges(nums):
    pairs=[]
    for n in sorted(nums):
        if pairs and n==pairs[-1][-1]+1:
            pairs[-1][-1]=n
        else:
            pairs.append([n,n])
    return ' '.join(str(a) if a==b else f'{a}-{b}' for a,b in pairs)


def reference_data(base):
    original=base/'comparison.csv'
    if read(base/'summary.json')['comparison']!=digest(original):
        raise ValueError('changed continuum results')
    with original.open(encoding='utf-8-sig') as f:
        rows=[a for a in DictReader(f) if a['variant']=='both']
    out={}
    for r in rows:
        k=tuple(int(r[a]) for a in ('table','group','mode'))
        out[k+('primary',)]=(Q(r['primary_lo']),Q(r['primary_hi']))
        out[k+('both',)]=(Q(r['lo']),Q(r['hi']))
    return out


def unpack(raw,rank):
    s=raw['scale']
    data={}
    for p,degree,sha,status,roots in raw['rows']:
        if p in data or len(roots)<rank:
            continue
        a,b=roots[rank-1]
        if not 0<=a<=b or b-a>1:
            raise ValueError('invalid certified interval')
        pair=Q(a,s),Q(b,s)
        om=bounds(pair,'Omega')
        val=om if raw['model']['unit']=='Omega' else bounds(pair,'lambda')
        prev=data.get(p-1)
        delta=distance(om,prev['omega']) if prev else None
        if prev and sha==prev['sha']:
            if om!=prev['omega']:
                raise ValueError('inconsistent roots for identical characteristic polynomials')
            delta=Q(0),Q(0)
        data[p]=dict(omega=om,value=val,sha=sha,unchanged=bool(prev and sha==prev['sha']),
                  delta=delta,small=delta is not None and delta[1]<=EPS,
                  borderline=delta is not None and delta[0]<=EPS<delta[1])
    return data


def mid(pair):
    if not pair:
        return ''
    return f'{float(sum(pair)/2):.16g}'


def assess(data,variant,lookup,prior,t1):
    g=data['model']
    t,i=g['table'],g['group']
    unit=g['unit']
    rank_data=[unpack(data,k) for k in range(1,g['modes']+1)]
    end=data['last']
    levels=range(data['first'],end+1)
    good=[{j for j in d if d[j]['small']} for d in rank_data]
    same=min(set.intersection(*good),default=None)
    explicit=[]
    scans=[]
    stops=[]
    for mode,d in enumerate(rank_data,1):
        key=t,i,mode
        ref=lookup[key]
        actual=prior[key+(variant,)]
        if unit not in ('Omega','lambda'):
            raise ValueError('unknown observable')
        common=dict(table=t,group=i,mode=mode,variant=variant,unit=unit,
                    reused=variant!=g['variant'],task=name(g))
        seen=good[mode-1]
        def point(p,printed):
            e=d.get(p)
            if e is None:
                return dict(p=p,printed=printed,value='',decision='missing',continuum_overlap='',
                            diff_continuum='',delta_Omega='',pass57='',unchanged='')
            return dict(p=p,printed=printed,value=mid(e['value']),decision=verdict(e['value'],printed),
                        continuum_overlap=distance(e['value'],actual)[0]==0,
                        diff_continuum=mid(distance(e['value'],actual)),delta_Omega=mid(e['delta']),
                        pass57='uncertain' if e['borderline'] else e['small'] if e['delta'] else '',
                        unchanged=e['unchanged'])
        for n in n_for(t,i):
            printed=ref if t!=1 else f"{t1[i-1]['n'+str(n)][mode-1]:.6f}"
            for offset in (-1,0,1):
                explicit.append(dict(**common,n=n,offset=offset,**point(n+offset,printed)))
        three=min((j for j in seen if j-1 in seen and j-2 in seen),default=None)
        for rule,p in [('first',min(seen,default=None)),('three',three),('together',same),('last',end)]:
            stops.append(dict(**common,rule=rule,**point(p,ref)))
        match=[p for p,r in d.items() if verdict(r['value'],ref)=='support']
        unresolved=[p for p,r in d.items() if verdict(r['value'],ref)=='unresolved']
        direct=[p for p,r in d.items() if distance(r['value'],actual)[0]==0]
        scans.append(dict(**common,printed=ref,max_p=end,match_count=len(match),
            match_p=ranges(match),match_stopped=ranges(set(match)&seen),unresolved=ranges(unresolved),
            missing=ranges(set(levels)-set(d)),nondistinct=ranges(p for p,r in d.items() if r['unchanged']),
            step_ambiguous=ranges(p for p,r in d.items() if r['borderline']),
            continuum_overlap=ranges(direct),stop_p=ranges(seen)))
    return explicit,scans,stops


def group_stats(rows,key):
    keys=sorted({(r['table'],r['variant'],r[key]) for r in rows})
    out=[]
    for t,v,label in keys:
        subset=[r for r in rows if r['table']==t and r['variant']==v and r[key]==label]
        count=Counter(r['decision'] for r in subset)
        out.append(dict(table=t,variant=v,**{key:label},total=len(subset),
               support=count['support'],difference=count['difference'],
               missing=count['missing'],unresolved=count['unresolved'],
               continuum_overlap=sum(r['continuum_overlap']==True for r in subset),
               unchanged=sum(r['unchanged']==True for r in subset)))
    return out


def inspect(base,continuum):
    prior=reference_data(continuum)
    order=read(base/'order.json')
    lookup=targets()
    table1=read(ROOT/'inputs/C3.json')['rows']
    tables=order['tables']
    rows=[[],[],[]]
    counts=Counter()
    with Hatchery(base) as h:
        if not all(s=='done' for s in h.snapshot()['status'].values()):
            raise ValueError('unfinished campaign')
        for g in models(tables,order['which']):
            raw=h.result(name(g))['values']
            if raw['model']!=g or raw['last']!=order['end']:
                raise ValueError('unexpected model or truncation')
            counts.update(r[3] for r in raw['rows'])
            variants=[g['variant']]
            if g['variant']=='primary' and 'both' in order['which'] and not any(
                     'fixed' in g['params'][side] for side in ['left','right']):
                variants.append('both')
            for variant in variants:
                for dest,source in zip(rows,assess(raw,variant,lookup,prior,table1),strict=True):
                    dest.extend(source)
        errors=h.verify()
    if errors:
        raise ValueError('invalid run: '+str(errors[:3]))
    return rows,counts


def save(base,continuum,folder):
    rows,counts=inspect(base,continuum)
    stats=group_stats(rows[0],'offset')
    rules=group_stats(rows[2],'rule')
    folder.mkdir(parents=True,exist_ok=False)
    hashes={}
    for n,which in zip(['specified','scan','stopping'],rows,strict=True):
        if not which:
            continue
        f=folder/(n+'.csv')
        export_csv(f,which)
        hashes[f.name]=digest(f)
    write(folder/'summary.json',dict(at=now(),run=base.name,order=digest(base/'order.json'),
          script=digest(__file__),prior=digest(continuum/'comparison.csv'),hashes=hashes,
          declared=stats,stopping=rules,polynomials=counts))
    print('polynomials',counts)
    for g in (stats,rules):
        print([(r['table'],r['variant'],r.get('rule',r.get('offset')),r['support'],r['total'],r['missing'])
                for r in g if r['variant']=='primary'])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run',type=Path,default='runs/P01/orders01')
    p.add_argument('--prior',type=Path,default='runs/P01/pen01')
    p.add_argument('--save',type=Path,required=True)
    a=p.parse_args()
    save(a.run,a.prior,a.save)
