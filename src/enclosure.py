"""Closed rational intervals, with explicit failure at unresolved divisions."""
from dataclasses import dataclass
from fractions import Fraction as F
from .ledger import require


@dataclass(frozen=True)
class Interval:
    lo:F
    hi:F

    def __post_init__(self):
        require(self.lo<=self.hi,'negative range')

    def __neg__(self):
        return Interval(-self.hi,-self.lo)

    def __add__(self,b):
        b=box(b)
        return Interval(self.lo+b.lo,self.hi+b.hi)

    __radd__=__add__

    def __sub__(self,b):
        return self+(-b)

    def __rsub__(self,b):
        return -self+b

    def __mul__(self,b):
        b=box(b)
        pts=[x*y for x in self.ends() for y in b.ends()]
        return Interval(min(pts),max(pts))

    __rmul__=__mul__

    def reciprocal(self):
        require(self.lo>0 or self.hi<0,'interval contains a pole')
        return Interval(F(1)/self.hi,F(1)/self.lo)

    def __truediv__(self,b):
        return self*box(b).reciprocal()

    def __rtruediv__(self,b):
        return self.reciprocal()*b

    def ends(self):
        return self.lo,self.hi

    def strings(self):
        return list(map(str,self.ends()))

    def sign(self):
        return 1 if self.lo>0 else -1 if self.hi<0 else 0

    def contains(self,x):
        return self.lo<=x<=self.hi


def box(x):
    if isinstance(x,Interval):
        return x
    if not isinstance(x,(int,F)) or isinstance(x,bool):
        raise ValueError('use exact scalars')
    return Interval(F(x),F(x))
