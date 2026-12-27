"""Certify print-window comparisons for an end-loaded uniform clamped beam.

The double-precision determinant supplies an estimate, never the sign of
the final comparison. A weak-form count bounds each requested ordinal.
All parameters use the decimal spelling of the parsed JSON numbers.
"""
from decimal import Decimal, localcontext
from fractions import Fraction as F
from functools import lru_cache
from .cases import model
from .ritz import assemble,certify
from .ledger import require


@lru_cache(maxsize=24)
def prepared(mu,gamma,delta,cut):
    return assemble(model(left=('fixed','fixed'),bodyR=(mu,gamma,delta)),cut)


def judge(lo,hi,left,right):
    require(lo<hi and left<=right,'invalid print intervals')
    if left<=lo and hi<=right:
        return 'inside'
    if hi<left:
        return 'below'
    if lo>right:
        return 'above'
    return 'uncertain'


def compare(parameters,rank,x,target,atol,rtol):
    params=tuple(F(str(parameters[k])) for k in ('mu','gamma','delta'))
    center=F(str(target))
    width=F(str(atol))+F(str(rtol))*center
    a,b=center-width,center+width
    scan=F(str(x))
    # A failed bracket may be due to the curvature cutoff, not the printed value.
    attempted=[]
    valid=None
    for cut in (16,24,32,44,60):
        weak=prepared(*params,cut)
        if valid is None:
            try:
                coarse=certify(weak,rank,guess=str(x))
            except ArithmeticError:
                attempted.append([cut,'indeterminate pivots'])
                continue
            if not coarse['certified']:
                attempted.append([cut,'coarse count not established'])
                continue
            valid=coarse
        verdict=judge(F(valid['lo']),F(valid['hi']),a,b)
        if verdict!='uncertain':
            break
        # Regenerate the estimate at higher precision only for a straddling interval.
        # The exact inertia signs independently check its proposed endpoints.
        try:
            fine=certify(weak,rank,radius='1e-18')
        except ArithmeticError:
            attempted.append([cut,'unresolved fine bracket'])
            continue
        if not fine['certified']:
            attempted.append([cut,'fine count not established'])
            continue
        valid=fine
        verdict=judge(F(valid['lo']),F(valid['hi']),a,b)
        if verdict!='uncertain':
            break
        attempted.append([cut,'window overlap'])
        break
    if valid is None:
        raise ArithmeticError('could not certify the reported root index near '+str(x)+' '+str(attempted))
    lo,hi=F(valid['lo']),F(valid['hi'])
    require(lo-F(2,10**11)<scan<hi+F(2,10**11),'inconsistent estimate and confirmed ordinal')
    value=(lo+hi)/2 if F(valid['hi'])-F(valid['lo'])<F(1,10**14) else scan
    if not lo<=value<=hi:
        value=(lo+hi)/2
    error=abs(value-center)
    with localcontext() as dc:
        dc.prec=42
        middle=str(Decimal(value.numerator)/Decimal(value.denominator))
    return dict(observed=float(value),error=float(error),ok=None if verdict=='uncertain' else verdict=='inside',
                decision=verdict,estimate=middle,original_scan=x,window=[str(a),str(b)],
                certificate=valid,refinements=attempted)
