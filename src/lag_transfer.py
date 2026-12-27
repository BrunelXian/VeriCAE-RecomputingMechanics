"""Apply two Table 2 hypotheses to previously computed, independently isolated roots of Tables 1–9."""
from collections import Counter,defaultdict
from fractions import Fraction as Q
from .degree import name
from .ledger import require
from .isolation import verdict
from .ordercheck import mid
from .tabledata import n_for


def choose(data,streak,eps):
    """No reference value, model parameters or table labels are available here."""
    count=0
    last=None
    for p,row in sorted(data.items()):
        d=row['delta']
        require(d is None or d[0]>eps or d[1]<=eps,'unresolved threshold')
        if last!=p-1 or not d or d[0]>eps:
            count=0
        else:
            count+=1
        last=p
        if count==streak:
            return p


def measure(g,var,mode,data,printed,continuous):
    table,group=g['table'],g['group']
    col=(group-1)%3+1 if table==3 else group
    for exponent in (5,6):
        eps=Q(1,10**exponent)
        for k in (3,4):
            p=choose(data,k,eps)
            again=[i for i,r in data.items() if p and i>p and r['delta'] and r['delta'][0]>eps]
            for take in ('start','last'):
                out=p-k if p and take=='start' else p
                val=data[out]['value'] if out is not None else None
                call=verdict(val,printed) if val else 'missing'
                require(call!='unresolved','undecided print window')
                yield dict(table=table,group=group,column=col,rank=mode,variant=var,source=name(g),
                    unit=g['unit'],threshold=f'1e-{exponent}',streak=k,report=take,
                    printed=printed,decision_p=p,output_p=out,observed=mid(val),
                    absolute_error=abs(float(sum(val)/2-Q(printed))) if val else None,decision=call,
                    lo=str(val[0]) if val else None,hi=str(val[1]) if val else None,
                    continuous=mid(continuous),baseline=verdict(continuous,printed),
                    change_vs_continuous=float((sum(val)-sum(continuous))/2) if val else None,
                    checks=' '.join(mid(data[i]['delta']) for i in range(p-k+1,p+1)) if p else None,
                    later_violation=min(again,default=None),nominal_n=n_for(table,group)[-1] if table<=4 else None)


def aggregate(rows):
    groups=defaultdict(list)
    lookup={}
    for r in rows:
        t=r['table']
        key=tuple(r[k] for k in ('variant','threshold','streak','report'))
        groups[t,key].append(r)
        if t>=3:
            groups[39,key].append(r)
        info=t,r['group'],r['rank'],*key
        require(info not in lookup,'duplicate row')
        lookup[info]=r
    sums=[]
    for (t,(variant,threshold,k,take)),part in sorted(groups.items()):
        counts=Counter(r['decision'] for r in part)
        used=[r for r in part if r['observed']!='']
        labels=[]
        if t in (2,3,4):
            for g in (1,2,3):
                col=[r for r in part if r['column']==g]
                require(col and len({e['nominal_n'] for e in col})==1,'n label')
                predicted=max([r['output_p'] for r in col]) if all(r['output_p'] for r in col) else None
                labels.append((col[0]['nominal_n'],predicted))
        sums.append(dict(table='3-9' if t==39 else t,variant=variant,threshold=threshold,streak=k,
                    report=take,total=len(part),hits=counts['support'],missing=counts['missing'],
                    miss=counts['difference'],base_hits=sum(r['baseline']=='support' for r in part),
                    max_abs_error=max((r['absolute_error'] for r in used),default=None),
                    later_violations=sum(r['later_violation'] is not None for r in used),
                    col_matches=sum(x==y for x,y in labels) if labels else None,
                    n_pairs=' '.join(f'{x}/{y}' for x,y in labels)))
    diffs=[]
    for key,r in lookup.items():
        t,g,i,v,e,k,take=key
        if k!=3 or take!='start' or e!='1e-5':
            continue
        other=lookup[t,g,i,v,e,4,take]
        if r['output_p']!=other['output_p'] or r['decision']!=other['decision']:
            diffs.append(dict(table=t,group=g,rank=i,variant=v,printed=r['printed'],
                 p3=r['output_p'],p4=other['output_p'],x3=r['observed'],x4=other['observed'],
                 result3=r['decision'],result4=other['decision']))
    return sums,diffs
