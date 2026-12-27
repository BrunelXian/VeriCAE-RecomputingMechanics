"""Check whether the search window affected any required positive root.

Rows already containing all requested ranks are reused unchanged. For the other
rows only, reconstruct the polynomial and test the entire unbounded tail using
a reciprocal variable. Never infer absence from a finite window alone.
"""
from copy import deepcopy
from hashlib import sha256
from fractions import Fraction as Q
from .taylor import Expansion
from .isolation import integers,changes,isolate
from .ledger import require


def tail(poly,exponent):
    # For z=L/u with L=2^h, u^d P(L/u) has coefficients in reverse order.
    # Descartes after u=t/(1+t) covers exactly the open interval (0,1).
    # The endpoint u=1 has already been counted by isolate.
    scale=[a<<(i*exponent) for i,a in enumerate(integers(poly))]
    return changes(scale[::-1])


def resolve(poly,counts,bits,threshold,required,prior):
    """Return a certified prefix or an explicit unresolved exception."""
    if not tail(poly,threshold):
        return prior,threshold,'empty_tail'
    scale=1<<bits
    for exp in counts:
        if exp<=threshold:
            continue
        result=[]
        for a,b in isolate(poly,required,bits=bits,horizon=exp):
            require((a*scale).denominator==(b*scale).denominator==1,'root cluster finer than declared grid')
            result.append([int(a*scale),int(b*scale)])
        require(result[:len(prior)]==prior and all(u[1]<v[0] for u,v in zip(result,result[1:])),
                'prefix or ordering changed')
        require(all(a>=scale*(1<<threshold) for a,b in result[len(prior):]),'root unexpectedly inside old domain')
        if len(result)==required:
            return result,exp,'prefix_full'
        if not tail(poly,exp):
            return result,exp,'empty_tail'
    raise ValueError('tail not certified at maximum exponent')


def extend(raw,counts,*,reverse=False):
    data=deepcopy(raw)
    required=data['model']['modes']
    bits=data['scale'].bit_length()-1
    require(data['searched_up_to']==1<<counts[0] and data['scale']==1<<bits,'unexpected scales')
    rows=data['rows']
    require(not data['notes'] and all(k in ('few','full') and (k=='full')==(len(pairs)==required)
            for _,_,_,k,pairs in rows),'corrupt or unresolved input')
    pending={row[0]:row for row in rows if row[3]=='few'}
    cert=[]
    if pending:
        if reverse:
            from .reverse import reverse as transform
            params,ratio=transform(data['model'])
        else:
            params,ratio=data['model']['params'],Q(1)
        series=Expansion(params)
        previous={}
        for p,poly,_ in series.determinants(series.columns(max(pending))):
            if p not in pending:
                continue
            row=pending.pop(p)
            degree,tag,_,prior=row[1:]
            if ratio!=1:
                poly=tuple(a/ratio**(2*i) for i,a in enumerate(poly))
            code=sha256(','.join(map(str,poly)).encode('ascii')).hexdigest()
            require(code==tag and len(poly)==degree+1,'polynomial or orientation changed')
            if tag not in previous:
                previous[tag]=resolve(poly,counts,bits,counts[0],required,prior)
            more,h,why=previous[tag]
            require(more[:len(prior)]==prior,'repeated polynomial mismatch')
            row[3]='full' if len(more)==required else 'few'
            row[4]=more
            cert.append(dict(p=p,sha256=code,before=len(prior),after=len(more),exponent=h,reason=why,
                additional=more[len(prior):]))
        require(not pending,'lost order')
    data['original_search']=data.pop('searched_up_to')
    data['tail_check']=cert
    return data
