"""Compare the accuracy and availability of several finite-truncation stopping tests.

All decisions use exact intervals in Omega. Comparison data is only passed
to the classifier after choosing orders from the finite spectra.
"""
from collections import Counter
from fractions import Fraction as Q
from .ledger import require
from .isolation import distance
from . import ritz,band

EPS=Q(1,1000000)
RULES=('first','changed','three','three_changed','last')
PAIR='paired'


def choose(data,end):
    """Only neighboring orders count. A gap resets the consecutive count."""
    good={p for p,r in data.items() if r['small']}
    different={p for p in good if not data[p]['unchanged']}
    three=lambda group:min((p for p in group if {p-1,p-2}<=group),default=None)
    return dict(first=min(good,default=None),changed=min(different,default=None),three=three(good),
                three_changed=three(different),last=end if end in data else None)


def paired(one,two):
    return min((p for p in one.keys()&two.keys() if one[p]['small'] and two[p]['small']
                and distance(one[p]['omega'],two[p]['omega'])[1]<=EPS),default=None)


def classify(observed,actual):
    a,b=observed
    x,y=actual
    require(0<=a<=b and 0<x<=y,'wrong interval')
    lo,hi=distance(observed,actual)
    relation='above' if a>y else 'below' if b<x else 'overlap'
    status='different' if lo>EPS else 'compatible' if hi<=EPS else 'unresolved'
    return relation,status,lo,hi


def ref_proof(model,refs):
    p=model['params']
    band.stability(p)
    exponent={'lambda':2,'Omega':1}[model['unit']]
    for cut in (28,40,56,72,96):
        system=ritz.assemble(p,cut)
        trials=[]
        for k in range(1,model['modes']+1):
            key=model['table'],model['group'],k,model['variant']
            a,b=refs[key]
            try:
                l=ritz.signature(system,a,model['unit'],True)
                r=ritz.signature(system,b,model['unit'])
            except ArithmeticError:
                break
            if (l.count('-'),r.count('-'))!=(k-1,k):
                break
            trials.append(dict(rank=k,cut=cut,left=l,right=r,lo=str(a**exponent),hi=str(b**exponent)))
        if len(trials)==model['modes']:
            return trials
    raise ArithmeticError('uncertified continuous reference')


def classify_orders(code,model,k,data,ref,choices,screen,choices_out,all_out,other=None):
    key=dict(model=code,table=model['table'],group=model['group'],variant=model['variant'],rank=k)
    actual=Q(ref['lo']),Q(ref['hi'])
    detail={}
    counts=Counter()
    for p,obs in data.items():
        rel,v,lo,hi=classify(obs['omega'],actual)
        detail[p]=(rel,v,lo,hi)
        counts[rel]+=1
        counts[v]+=1
    if other is None:
        all_out.append(dict(**key,**{s:counts[s] for s in (
            'above','below','overlap','different','compatible','unresolved')},missing=126-len(data)))
    for rule,p in choices.items():
        m=data.get(p)
        row=dict(**key,rule=rule,p=p,status='missing',relation='',coarse='',same_poly='',
                 omega_lo='',omega_hi='',ref_lo=ref['lo'],ref_hi=ref['hi'],difference_min='',
                 difference_max='',step_max='',cross_max='',root_polynomial='')
        if m:
            rel,v,lo,hi=detail[p]
            row.update(status=v,relation=rel,same_poly=m['unchanged'],
                       omega_lo=str(m['omega'][0]),omega_hi=str(m['omega'][1]),
                       difference_min=str(lo),difference_max=str(hi),
                       step_max=str(m['delta'][1]) if m['delta'] else '',
                       cross_max=str(distance(m['omega'],other[p]['omega'])[1]) if other else '',
                       root_polynomial=m['sha'])
        if rule in ('first','last'):
            old=screen[code,k,rule]
            require((str(p) if p is not None else '')==old['p'] or
                    (not p and rule=='last' and old['window'] in ('missing','outside') and old['p']=='128'),'different selected order')
            row['coarse']=old['screen']
        choices_out.append(row)


def stats(data):
    out={}
    for rule in (*RULES,PAIR):
        rows=[r for r in data if r['rule']==rule]
        c=Counter(r['status'] for r in rows)
        bad=[r for r in rows if r['status']=='different']
        top=max(bad,key=lambda r:Q(r['difference_min']),default=None)
        out[rule]=dict(total=len(rows),**{v:c[v] for v in ('missing','different','compatible','unresolved')},
                over=sum(r['relation']=='above' for r in bad),identical=sum(bool(r['same_poly']) for r in bad),
                coarse_open=dict(Counter(r['status'] for r in rows if r['coarse']=='open')),
                worst=top,by_table={str(t):dict(Counter(r['status'] for r in rows if str(r['table'])==str(t)))
                       for t in range(1,10)})
    return out
