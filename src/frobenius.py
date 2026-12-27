"""P01 Table 6, alpha = 2 only. Run with Python 3.12, no external modules.

Integer intervals bound the two Frobenius solutions of each second-order
factor, their boundary determinant and its signs. The trace test counts roots.
Extracted from the sealed taper_solution/out/cone_check.py. No table data.
"""
from decimal import Decimal, localcontext
from fractions import Fraction as Q
from math import factorial


GRID = 10**16                   # integer trial q represents r = q / GRID
SCALE = 10**75                  # interval endpoints in units of 1/SCALE
N, M = 100, 85                  # Frobenius and atanh(1/3) cutoffs


class I:
    """Closed intervals. Every division rounds each endpoint outwards."""
    __slots__ = ("lo", "hi")

    def __init__(self, lo, hi):
        self.lo, self.hi = lo, hi

    def __neg__(self):
        return I(-self.hi, -self.lo)

    def __add__(self, b):
        return I(self.lo + b.lo, self.hi + b.hi)

    def __sub__(self, b):
        return I(self.lo - b.hi, self.hi - b.lo)

    def __mul__(self, b):
        if isinstance(b, int) and b >= 0:
            return I(self.lo * b, self.hi * b)
        p = (self.lo*b.lo, self.lo*b.hi, self.hi*b.lo, self.hi*b.hi)
        return I(min(p) // SCALE, -((-max(p)) // SCALE))

    def div(self, n):
        if not isinstance(n, int) or n <= 0:
            raise ValueError("positive integer divisor required")
        return I(self.lo // n, -((-self.hi) // n))

    def sign(self):
        if self.lo > 0:
            return 1
        if self.hi < 0:
            return -1
        raise ArithmeticError("determinant sign unresolved")


def enc(x):
    z = Q(x) * SCALE
    return I(z.numerator // z.denominator, -((-z.numerator) // z.denominator))


ZERO, ONE = enc(0), enc(1)
ln_sum = sum(Q(2, 3**(2*k+1) * (2*k+1)) for k in range(M))
ln_err = Q(2, 3**(2*M+1) * (2*M+1)) * Q(9, 8)
LN2 = I(enc(ln_sum).lo, enc(ln_sum + ln_err).hi)
k = N + 1
if Q(200, k*k) >= Q(1, 2):
    raise ValueError("cutoff insufficient for the uniform tail bound")
err = enc(Q(4*k*k * 200**k, factorial(k)*factorial(k+2))).hi
TAIL = I(-err, err)
h = Q(0)
harm = []
for n in range(1, N+1):
    h += Q(n+1, n*(n+2))
    harm.append(enc(h))


def basis(s, t):
    """Two (value, d/dt) columns at t=1 or 2 for t*f'' + 3*f' = s*f."""
    if t not in (1, 2):
        raise ValueError("endpoint must be 1 or 2")
    logt = ZERO if t == 1 else LN2
    term = f = ONE
    df = b = db = ZERO
    z = s * t
    for n, hn in enumerate(harm, 1):
        term = (term*z).div(n*(n+2))
        aux = term * hn
        f, df = f + term, df + (term*n).div(t)
        b, db = b + aux, db + (aux*n).div(t)
    f, df, b, db = f + TAIL, df + TAIL, b + TAIL, db + TAIL
    g = ONE.div(t*t) - s.div(t) + s*s*(b - (f*logt).div(2))
    dg = -enc(2).div(t**3) + s.div(t*t) + s*s*(db - (df*logt).div(2) - f.div(2*t))
    # Independent invariant of each second-order equation.
    w = f*dg - df*g + enc(Q(2, t**3))
    if not w.lo <= 0 <= w.hi:
        raise ArithmeticError("Wronskian invariant failed")
    return (f, df), (g, dg)


def det4(cols):
    a, b, c, d = cols
    def minor(x, y, i, j):
        return x[i]*y[j] - x[j]*y[i]
    return (minor(a,b,0,1)*minor(c,d,2,3) - minor(a,b,0,2)*minor(c,d,1,3)
            + minor(a,b,0,3)*minor(c,d,1,2) + minor(a,b,1,2)*minor(c,d,0,3)
            - minor(a,b,1,3)*minor(c,d,0,2) + minor(a,b,2,3)*minor(c,d,0,1))


def columns(om, mass, inertia):
    lam = om * om
    cols = []
    for s in (om, -om):
        for (u, v), (w, z) in zip(basis(s, 1), basis(s, 2)):
            cols.append((w, z, s*u + (inertia*lam - enc(3))*v, s*v - mass*lam*u))
    return cols


def determinant(q, mass, inertia):
    if not 0 < q <= 10*GRID:
        raise ValueError("tail estimates require 0 < r <= 10")
    return det4(columns(enc(Q(q*q, GRID*GRID)), mass, inertia))


def diagnostics(a, b, m, j):
    """Signs throughout [a,b]. Replace the slope row with the t^-2 row."""
    if not 0 < a < b <= 10:
        raise ValueError("interval outside the uniform bounds")
    om = I(enc(a*a).lo, enc(b*b).hi)
    cols = columns(om, enc(m), enc(j))
    f, df = cols[0][:2]
    g, dg = cols[2][:2]
    reg = f*dg - df*g
    limit2 = det4([(u, pole, r1, r2) for (u,v,r1,r2), pole
                   in zip(cols, (ZERO,ONE,ZERO,ONE))])
    return {"regular_clamp_sign": reg.sign(), "twice_scaled_limit_sign": limit2.sign(),
            "twice_scaled_limit_interval": [fmt(Q(limit2.lo,SCALE), 75),
                                             fmt(Q(limit2.hi,SCALE), 75)]}


def brackets(m, j):
    """Grid locates sign changes only. The separate trace test rules out gaps."""
    mass, inertia = enc(m), enc(j)
    signs = {}
    def sign(q):
        if q not in signs:
            signs[q] = determinant(q, mass, inertia).sign()
        return signs[q]

    step = GRID // 8
    roots = []
    for right in range(2*step, 10*GRID+1, step):
        a, b = right-step, right
        if sign(a) == sign(b):
            continue
        while b-a > 1:
            c = (a+b) // 2
            if sign(a) == sign(c):
                a = c
            else:
                b = c
        if sign(a) == sign(b) or (roots and roots[-1][1] >= Q(a, GRID)):
            raise ArithmeticError("non-isolating candidate")
        roots.append((Q(a, GRID), Q(b, GRID), sign(a), sign(b)))
        if len(roots) == 3:
            return roots
    raise ArithmeticError("fewer than three candidate intervals")


def fmt(x, places=16):
    # Display only. All sign, trace and rounding tests use integers/rationals.
    with localcontext() as ctx:
        ctx.prec = 180
        return format(Decimal(x.numerator)/Decimal(x.denominator), f".{places}f")
