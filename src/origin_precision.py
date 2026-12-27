"""Test proposed 24-place brackets against the independent exact weak-form counts."""
from fractions import Fraction as Q
from . import ritz
from .ledger import require


def evidence(params,lo,hi,n,k):
    require(0<lo<hi,'invalid enclosure')
    system=ritz.assemble(params,n)
    sides={}
    for label,value,index in [('lo',lo,k-1),('hi',hi,k)]:
        trials={}
        for tail in (False,True):
            try:
                pivots=ritz.signature(system,value,lower=tail)
                result=dict(negative=pivots.count('-'),pivots=pivots)
            except ArithmeticError as exc:
                result=dict(negative=None,unresolved=str(exc))
            trials['upper_count' if tail else 'lower_count']=result
        sides[label]=dict(value=str(value),index=index,counts=trials,
                       certified=all(r['negative']==index for r in trials.values()))
    return dict(n=n,**sides,confirmed=all(s['certified'] for s in sides.values()))


def same_rounding(*pairs,limit=26):
    """Report every proven decimal place. If any interval touches a tie, skip that place."""
    lo=min(a for a,b in pairs)
    hi=max(b for a,b in pairs)
    require(0<=lo<=hi,'expected nonnegative frequency')
    places=[]
    for p in range(limit+1):
        scale=10**p
        n=(lo*scale+Q(1,2))//1
        if 2*lo*scale>2*n-1 and 2*hi*scale<2*n+1:
            places.append(p)
    return places
