"""Format nonnegative rational enclosures without going through a binary float."""
from fractions import Fraction as Q


def scaled(n,places):
    """Exact decimal n * 10**(-places). Keep a common unit for comparisons."""
    if places<=0:
        return str(n*10**(-places))
    sign='-' if n<0 else ''
    digits=str(abs(n)).zfill(places+1)
    return sign+digits[:-places]+'.'+digits[-places:]


def exponent(value):
    if value<=0:
        raise ValueError('positive magnitude needed')
    e=len(str(value.numerator))-len(str(value.denominator))
    return e if value>=Q(10)**e else e-1


def estimate(pair,digits=16):
    """At most digits significant figures. A displayed value must cover both endpoints.

    Exact rational rounding is monotone. If both endpoints have the same
    rounded value at the reported decimal place, all enclosed values do too.
    If none of the requested precisions is supported, show the interval.
    """
    if type(digits) is not int or not 1<=digits<=60:
        raise ValueError('invalid significant figures')
    lo,hi=map(Q,pair)
    if not 0<=lo<=hi:
        raise ValueError('invalid nonnegative enclosure')
    if hi==0:
        return dict(text='0',nearest='0',places=0,certain=True)
    mid=(lo+hi)/2
    e=exponent(mid)
    target=digits-1-e
    factor=Q(10)**target
    nearest=scaled(round(mid*factor),target)
    for places in range(target,-e-1,-1):
        l,r=round(lo*factor),round(hi*factor)
        if l==r:
            return dict(text=scaled(l,places),nearest=nearest,places=places,certain=places==target)
        factor/=10
    return dict(text=f'[{lo}, {hi}]',nearest=nearest,places=None,certain=False)


def confirmed(pair):
    return estimate(pair)['text'] if pair else ''
