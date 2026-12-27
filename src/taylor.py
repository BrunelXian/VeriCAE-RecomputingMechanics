"""Rational finite Taylor series for (P Y'')''-(S Y')'+K Y = z A Y.

C[j] holds a polynomial in z, the coefficient of X^j. Natural boundary
rows are evaluated on this same truncated displacement. No roots or
coefficients from the paper are used in constructing the two columns.
"""
from fractions import Fraction as Q
from functools import reduce


def rat(x):
    if isinstance(x,bool):
        raise ValueError('boolean coefficient')
    return Q(str(x))


def trim(c):
    while len(c)>1 and not c[-1]:
        c.pop()
    return tuple(c)


def prod(p,q):
    out=[Q(0)]*(len(p)+len(q)-1)
    for i,a in enumerate(p):
        if a:
            for j,b in enumerate(q):
                if b:
                    out[i+j]+=a*b
    return trim(out)


def lin(*pairs):
    a=[Q(0)]*max(len(p) for v,p in pairs)
    for x,p in pairs:
        if x:
            for j,c in enumerate(p):
                if c:
                    a[j]+=x*c
    return trim(a)


def scale(x,p):
    return trim([x*y for y in p])


def z(p):
    return (Q(0),)+tuple(p) if any(p) else (Q(0),)


def eval_at(p,x):
    out=Q(0)
    for y in reversed(p):
        out=out*x+y
    return out


class Expansion:
    def __init__(self,model):
        b,h,self.s,self.t,self.k=[rat(model[name]) for name in ('ab','ah','S','S1','K')]
        if min(b,h)<=0:
            raise ValueError('nonpositive section')
        self.ratio=b*h**3
        self.mean=(2*b*h+b+h+2)/6
        base=(Q(1),b-1)
        factor=(Q(1),h-1)
        self.area=prod(base,factor)
        self.flex=prod(self.area,prod(factor,factor))
        def joint(values,body):
            kt,kr=(rat(v) if v!='fixed' else None for v in values)
            mu,g,d=map(rat,body)
            return kt,kr,self.mean*mu,g,d
        self.left=joint(model['left'],model['bodyL'])
        self.right=joint(model['right'],model['bodyR'])
        self.grad_left=self.flex[1] if len(self.flex)>1 else Q(0)
        self.grad_right=sum(Q(i)*v for i,v in enumerate(self.flex))/self.ratio
        if sum(self.area)!=b*h or sum(self.flex)!=self.ratio:
            raise ArithmeticError('endpoint scaling')

    def seeds(self,column):
        kt,kr,m,g,d=self.left
        # Free initial data: unrestrained displacement and slope, followed
        # by curvature/shear replacing otherwise prescribed endpoint values.
        free=[i for i,k in enumerate([kt,kr]) if k is not None]
        if kr is None:
            free.append(2)
        if kt is None:
            free.append(3)
        u,v,c,w=[(Q(i==free[column]),) for i in range(4)]
        if kr is not None:
            c=lin((kr,v),(m*d,z(u)),(-m*(d*d+g*g),z(v)))
        if kt is not None:
            w=lin((-self.grad_left,c),(self.s,v),(-kt,u),(m,z(u)),(-m*d,z(v)))
        return [u,v,scale(Q(1,2),c),scale(Q(1,6),w)]

    def next(self,c):
        # Match the coefficient of X^k before dividing by P.
        j=len(c)
        k=j-4
        w=(k+1)*(k+2)
        bending=[(-a*w*(j-i)*(j-i-1),c[j-i]) for i,a in enumerate(self.flex) if i]
        axial=[(self.s*w,c[k+2]),(self.t*(k+1)**2,c[k+1]),(-self.k,c[k])]
        moving=[(a,z(c[k-i])) for i,a in enumerate(self.area) if i<=k]
        return scale(Q(1,w*j*(j-1)),lin(*bending,*axial,*moving))

    def columns(self,degree,negative_c5=False):
        if type(degree) is not int or not 3<=degree<=300:
            raise ValueError('degree range')
        cs=[self.seeds(0),self.seeds(1)]
        for j in range(4,degree+1):
            for col,c in enumerate(cs):
                a=self.next(c)
                if negative_c5 and j==5 and col==1:
                    if a[0]!=Q(1333,21870):
                        raise ValueError('C5 sign variant restricted to the wedge example')
                    a=(-a[0],*a[1:])
                c.append(a)
        return cs

    def end(self,j,c):
        """Contribution to moment and shear rows at X=1, on the right EI scale."""
        kt,kr,m,g,d=self.right
        m=m/self.ratio
        slope=j
        curv=j*(j-1)
        shear=curv*(j-2)+self.grad_right*curv-(self.s+self.t)*j/self.ratio
        mm=(Q(j),Q(0)) if kr is None else (curv+kr*slope,-m*(d+(g*g+d*d)*slope))
        vv=(Q(1),Q(0)) if kt is None else (shear-kt,m*(1+d*slope))
        return [lin((a,c),(b,z(c))) for a,b in (mm,vv)]

    def determinants(self,columns,start=3):
        if len(columns)!=2 or len(columns[0])!=len(columns[1]):
            raise ValueError('two matching columns required')
        rows=[(Q(0),)]*4
        for j,(a,b) in enumerate(zip(*columns,strict=True)):
            terms=self.end(j,a)+self.end(j,b)
            rows=[lin((1,v),(1,w)) for v,w in zip(rows,terms,strict=True)]
            if j>=start:
                ma,va,mb,vb=rows
                det=lin((1,prod(ma,vb)),(-1,prod(mb,va)))
                yield j,det,rows


def direct_wedge(depth):
    """Direct long sum, Eq. (71), with Eq. (67)–(68) initial data."""
    beta=Q(1,3)
    s=Q(16,27)
    columns=[]
    for u,v in [(Q(1),Q(0)),(Q(0),Q(1))]:
        c=[(u,),(v,),(v/2,),(((3*beta+s)*v-100*u)/6,)]
        for k in range(4,depth+1):
            terms=[]
            for j in range(k-3):
                b=beta**(k-j-4)
                terms.extend([(b*6*beta*(j+3)*(j+2)*(j+1),c[j+3]),
                        (-b*(j+2)*(j+1)*(k-j-3)*(6*beta**2-Q(k-j-2,2)*s),c[j+2]),
                        (b*(k-j-3),z(c[j]))])
            c.append(scale(Q(1,k*(k-1)*(k-2)*(k-3)),lin(*terms)))
        columns.append(c)
    return columns
