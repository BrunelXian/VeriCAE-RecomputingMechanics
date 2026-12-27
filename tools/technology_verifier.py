"""Independent beam calculations ported from the eighth historical review.

Self-check only. The archived opinion covered a different edition. No archived
data, worker or numerical implementation is loaded. The fixed examples cover
one Table 1 rank and a separate artificial Table 8 mass perturbation.

The finite test builds the state in the physical coordinate, truncates only
the displacement, and counts roots of the resulting rational polynomial.
The continuum test bounds the Schur complement for endpoint traces using
rational residuals. Decimal proposals never determine an inertia sign.
"""
from decimal import Decimal as D, localcontext
from fractions import Fraction as Q
from functools import cache
import json
import math
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ArithmeticError(message)


def d(s):
    if isinstance(s,D): return s
    q=Q(str(s))
    return D(q.numerator)/q.denominator


def terms(m,x,h,z):
    # t=(X-x)/h. First-order equations u'=w, P w'=M, M'=V+S w, V'=(z A-K)u.
    B,H,S,T,K=[d(m[k]) for k in ('ab','ah','S','S1','K')]
    b,B=1+(B-1)*x,(B-1)*h
    a,H=1+(H-1)*x,(H-1)*h
    p0=b*a**3
    p1=B*a**3+3*b*a*a*H
    p2=3*B*a*a*H+3*b*a*H*H
    p3=3*B*a*H*H+b*H**3
    p4=B*H**3
    return (p0,p1,p2,p3,p4,S+T*x,T*h,z*b*a-K,z*(b*H+a*B),z*B*H)


def propagate(coeff,h,p,initial,displacement=False):
    p0,p1,p2,p3,p4,S,T,Z0,Z1,Z2=coeff
    u,w,M,V=initial
    u1=u2=w1=c1=c2=c3=c4=D(0)
    U,W,R,Y=u,w,M,V
    if displacement: a=[u]
    for j in range(1,p+1):
        c=(M-p1*c1-p2*c2-p3*c3-p4*c4)/p0
        c4,c3,c2,c1=c3,c2,c1,c
        f=h/j
        un,wn,Mn,Vn=f*w,f*c,f*(V+S*w+T*w1),f*(Z0*u+Z1*u1+Z2*u2)
        u2,u1,w1=u1,u,w
        u,w,M,V=un,wn,Mn,Vn
        if displacement: a.append(u)
        else: U+=u; W+=w; R+=M; Y+=V
    if displacement: return a
    return U,W,R,Y
I4=[[D(i==j) for j in range(4)] for i in range(4)]


def q(v): return Q(str(v))
zero=[Q(0)]
def trim(w):
    while len(w)>1 and w[-1]==0: w.pop()
    return w
def combine(*items):
    v=[Q(0)]*max(len(b) for a,b in items)
    for a,b in items:
        if not a: continue
        for j,t in enumerate(b):
            if t: v[j]+=a*t
    return trim(v)
def multiply(a,b):
    v=[Q(0)]*(len(a)+len(b)-1)
    for i,x in enumerate(a):
        if x:
            for j,y in enumerate(b):
                if y: v[i+j]+=x*y
    return trim(v)


def support(m,side):
    # side -1 at 0, +1 at 1. Stiffness minus z times inertia.
    kt,kr=m['right' if side==1 else 'left']
    mu,g,h=map(q,m['bodyR' if side==1 else 'bodyL'])
    b,a=q(m['ab']),q(m['ah'])
    p=b*a**3 if side==1 else Q(1)
    M=mu*(2+2*b*a+a+b)/6
    return (None if kt=='fixed' else [p*q(kt),-M], [0,-side*M*h],
            None if kr=='fixed' else [p*q(kr),-M*(g*g+h*h)])


def column(m,rev,j,maximum):
    # Work in t=X if forward, t=X-1 otherwise. Evaluate at t=r=+1/-1.
    r=(-1 if rev else 1)
    x0=int(rev)
    b,h,s,T,k=(q(m[key]) for key in ('ab','ah','S','S1','K'))
    B=[1+(b-1)*x0,b-1]
    H=[1+(h-1)*x0,h-1]
    P=multiply(B,multiply(H,multiply(H,H)))+[0]*4
    A=multiply(B,H)+[0]*2
    S=s+T*x0
    a,c,e=support(m,-r)
    free=(['u'] if a is not None else [])+(['w'] if e is not None else [])+(['R'] if e is None else [])+(['V'] if a is None else [])
    u=[Q(free[j]=='u')]; w=[Q(free[j]=='w')*r]
    M=combine((r*u[0],c),(r*w[0],e)) if e is not None else [P[0]*int(free[j]=='R')]
    V=combine((-r*u[0],a),(-r*w[0],c)) if a is not None else combine((P[1]/P[0],M),(-S,w),(r*P[0],[int(free[j]=='V')]))
    c1=c2=c3=c4=w1=u1=u2=zero
    U=W=Y=L=zero
    for i in range(maximum+1):
        # u,w,M,V state in Taylor powers of the signed distance from originating endpoint.
        v=r**i
        U=combine((1,U),(v,u))
        W=combine((1,W),(v*r*i,u))
        Y=combine((1,Y),(v*i*(i-1),u))
        L=combine((1,L),(v*r*i*(i-1)*(i-2),u))
        yield U,W,Y,L
        j=i+1
        f=Q(1,j)
        wn=combine((f/P[0],M),(-f*P[1]/P[0],c1),(-f*P[2]/P[0],c2),(-f*P[3]/P[0],c3),(-f*P[4]/P[0],c4))
        c4,c3,c2,c1=c3,c2,c1,combine((j,wn))
        Mn=combine((f,V),(f*S,w),(f*T,w1))
        Vn=combine((-f*k,u),(f*A[0],[0]+u),(f*A[1],[0]+u1),(f*A[2],[0]+u2))
        M,V,w1,w,u2,u1,u=Mn,Vn,w,wn,u1,u,combine((f,w))


def determinant(m,rev,u1,u2):
    r=-1 if rev else 1
    b,h,s,T=(q(m[key]) for key in ('ab','ah','S','S1'))
    a,c,e=support(m,r)
    P=b*h**3 if r==1 else Q(1)
    g=(b-1)/(b if r==1 else 1)+3*(h-1)/(h if r==1 else 1)
    S=s+T*(1-int(rev))
    def resid(U,W,Y,L):
        mm=combine((1,Y),(r/P,multiply(c,U)),(r/P,multiply(e,W))) if e is not None else combine((r,W))
        vv=combine((r,L),(r*g,Y),(-r*S/P,W),(-1/P,multiply(a,U)),(-1/P,multiply(c,W))) if a is not None else U
        return mm,vv
    A,B=resid(*u1)
    C,F=resid(*u2)
    return combine((1,multiply(A,F)),(-1,multiply(C,B)))


def series(m,rev,powers):
    columns=[column(m,rev,i,max(powers)) for i in (0,1)]
    for i,(u,v) in enumerate(zip(*columns)):
        if i in powers: yield i,determinant(m,rev,u,v)

@cache
def binrow(n): return [math.comb(n,k) for k in range(n+1)]
def intpoly(p):
    scale=math.lcm(*(v.denominator for v in p))
    return [v.numerator*(scale//v.denominator) for v in p]


def variations(P,a,b,detail=False):
    # Homogeneous Horner evaluation of (1+t)^d P((a+b*t)/(1+t)).
    # This counts a supplied interval directly, with no original isolation code.
    den=math.lcm(a.denominator,b.denominator)
    x,y=int(a*den),int(b*den)
    c=P[-1:]
    mul=1
    for i,v in enumerate(P[-2::-1],1):
        mul*=den
        v*=mul
        row=binrow(i)
        c=[x*c[0]+v]+[x*c[j]+y*c[j-1]+v*row[j] for j in range(1,i)]+[y*c[-1]+v]
    signs=[1 if k>0 else -1 if k<0 else 0 for k in c]
    non=[k for k in signs if k]
    v=sum(j!=k for j,k in zip(non,non[1:]))
    return (v,signs) if detail else v


def count(P,a,b,depth=0):
    v=variations(P,a,b)
    if v<2:return v
    require(depth < 80, "finite root cluster unresolved")
    c=(a+b)/2
    return count(P,a,c,depth+1)+count(P,c,b,depth+1)+int(evalq(P,c)==0)
def evalq(P,x):
    val=0
    for k in reversed(P): val=val*x+k
    return val

one=Q(1)
def trials(m,z,N,i,p=53):
    # Four shape functions for unit u, du/dt at each element end. t=N*X-i.
    h=D(1)/N
    par=terms(m,i*h,h,d(z))
    cols=[propagate(par,h,p,u,True) for u in I4]
    x=[sum(col) for col in cols]
    y=[sum(j*v for j,v in enumerate(col)) for col in cols]
    det=x[2]*y[3]-x[3]*y[2]
    den=10**(p-7)
    out=[]
    for j in range(4):
        r=I4[j][2]-I4[j][0]*x[0]-N*I4[j][1]*x[1]
        s=I4[j][3]-I4[j][0]*y[0]-N*I4[j][1]*y[1]
        M=(r*y[3]-s*x[3])/det
        V=(s*x[2]-r*y[2])/det
        u=[int(((M*c+V*f+(a if j==0 else N*b if j==1 else 0))*den).to_integral_value())
           for a,b,c,f in zip(*cols)]
        u[0],u[1]=den*int(j==0),den*int(j==1)
        dr=den*int(j==2)-sum(u)
        ds=den*int(j==3)-sum(k*v for k,v in enumerate(u))
        u[2]+=3*dr-ds
        u[3]+=ds-2*dr
        require([u[0], u[1], sum(u), sum((k * v for k, v in enumerate(u)))] == [den * int(t == j) for t in range(4)], "inexact endpoint traces")
        out.append(u)
    return out,den


def times(c,u):
    a=[0]*(len(c)+len(u)-1)
    for j,v in enumerate(c):
        if v:
            for k,w in enumerate(u):
                a[k+j]+=v*w
    return a
def diff(u):return [i*c for i,c in enumerate(u) if i]
def enclosure(m,z,N,i,p,C):
    # h^3 times original bilinear form on the element.
    U,scale=trials(m,z,N,i,p)
    b,h,s,r,k=[q(m[v]) for v in ('ab','ah','S','S1','K')]
    B=[1+(b-1)*i/N,(b-1)/N]
    H=[1+(h-1)*i/N,(h-1)/N]
    A=times(B,H)
    P=times(A,times(H,H))
    L=[(s+r*i/N)/N**2,r/N**3]
    G=[-z*a/N**4 for a in A]
    G[0]+=k/N**4
    size=math.lcm(*(v.denominator for v in P+L+G))
    P,L,G=([int(size*x) for x in t] for t in (P,L,G))
    den=scale*size
    total_r=0; total_u=0
    F=[]
    for u in U:
        B2=times(P,diff(diff(u)))
        V=[x-y for x,y in zip(diff(B2),times(L,diff(u))+[0])]
        require(len(V) == len(B2) - 1, "inconsistent residual polynomial size")
        res=times(G,u)
        for j,v in enumerate(diff(V)):res[j]+=v
        total_r+=sum(map(abs,res))
        total_u+=sum(map(abs,u))
        F.append([V[0],-B2[0],-sum(V),sum(B2)])
    R=Q(total_r,den); H=Q(total_u,scale)
    # For traces v, |b(Uv,Uv)-v'Fv| <= R H |v|^2.
    # Dirichlet bubble correction is positive semidefinite and <= R^2/(81 C).
    gap=R*H+R*R/(81*C)
    E=[[Q(F[j][k]+F[k][j],2*den) for k in range(4)] for j in range(4)]
    return E,gap,R


def signature(M,sign,delta,dofs):
    # Exact banded LDL, no roundoff. Any zero pivot invalidates this run.
    A=[r[:] for r in M]
    for i in dofs:A[i][i]+=sign*delta[i]
    piv=[]
    for i in dofs:
        x=A[i][i]
        require(x != 0, "zero inertia pivot")
        piv.append('-' if x<0 else '+')
        reach=[j for j in dofs if i<j<=i+3]
        for j in reach:
            for k in reach:
                if k>=j:A[j][k]-=A[i][j]*A[i][k]/x
    return ''.join(piv)


def pairtest(m,z,p):
    require(type(z) is Q and z > 0, "expected a positive rational spectral parameter")
    b,h,s,r,k=(q(m[v]) for v in ('ab','ah','S','S1','K'))
    require(b > 0 and h > 0 and (k >= 0), "unsupported taper or foundation")
    Amin=min(one,b)*min(one,h)**3
    Amax=max(one,b)*max(one,h)
    Sneg=min(0,s,s+r)
    N=5
    while True:
        C=Amin+Q(Sneg,9*N*N)-z*Amax/(81*N**4)
        if C>Amin/8:break
        N+=1
    row=2*N+2
    M=[[Q(0)]*row for _ in range(row)]
    delta=[Q(0)]*row
    worst=Q(0)
    for i in range(N):
        E,err,R=enclosure(m,z,N,i,p,C)
        worst=max(worst,R)
        for j in range(4):
            delta[2*i+j]+=err
            for t in range(4):M[2*i+j][2*i+t]+=E[j][t]
    dofs=list(range(row))
    for side,i in [(-1,0),(1,2*N)]:
        u,c,w=support(m,side)
        # Endpoint quadratic form multiplied by h^3; physical slope=N*u_t.
        if u is None:dofs.remove(i)
        else:M[i][i]+=(u[0]+z*u[1])/N**3
        if w is None:dofs.remove(i+1)
        else:M[i+1][i+1]+=(w[0]+z*w[1])/N
        M[i][i+1]+=(c[0]+z*c[1])/N**2
        M[i+1][i]=M[i][i+1]
    plus=signature(M,1,delta,dofs)
    minus=signature(M,-1,delta,dofs)
    return dict(n=N,minC=str(C),max_residual=f'{float(worst):.5e}',radius=f'{float(max(delta)):.5e}',
                upper_form=plus,lower_form=minus,counts=[plus.count('-'),minus.count('-')])


def moment(poly,power):
    return sum(a/Q(power+i+1) for i,a in enumerate(poly))
def captest(max_degree,lam,mu):
    # B_z in trace-complete polynomial trial space span{1,X,...,X^n}.
    # P=(1+X/2)^4, A=(1+X/2)^2. Both ends have springs.
    S=Q(405,8)
    P=[Q(1),Q(2),Q(3,2),Q(1,2),Q(1,16)]
    A=[Q(1),Q(1),Q(1,4)]
    z=lam**4
    def entry(i,j):
        stiff=Q(int(i==j and i in [0,1])) + Q(2025,4)*(1+i*j)
        if i*j:stiff+=S*i*j/(i+j-1)
        if min(i,j)>1:stiff+=i*(i-1)*j*(j-1)*moment(P,i+j-4)
        mass=moment(A,i+j)+Q(19,12)*mu
        return stiff-z*mass
    mat=[[entry(i,j) for i in range(max_degree+1)] for j in range(max_degree+1)]
    pivots=[]
    for i in range(max_degree+1):
        p=mat[i][i]
        require(p, "zero trial-space pivot")
        pivots.append(p)
        for j in range(i+1,max_degree+1):
            for k in range(j,max_degree+1):mat[j][k]-=mat[i][j]*mat[i][k]/p
        if sum(v<0 for v in pivots)==5:
            return i
    raise ArithmeticError('no common bound')


def audit_window(model, degree, target, tolerance):
    """Cross-check the first printed lambda against both calculations."""
    require(0 < tolerance < target and degree >= 4, "invalid window")
    lo, hi = (target - tolerance)**4, (target + tolerance)**4
    (_, polynomial), = series(model, False, [degree])
    p = intpoly(polynomial)
    require(evalq(p, lo) and evalq(p, hi), "boundary root unresolved")
    before, inside = count(p, Q(0), lo), count(p, lo, hi)
    with localcontext() as ctx:
        ctx.prec = 84
        endpoints = [pairtest(model, t, 53)['counts'] for t in (lo, hi)]
    return dict(finite_prefix=before, finite_inside=inside, continuum_counts=endpoints,
                compatible=before == 0 and inside == 1 and endpoints == [[0, 0], [1, 1]])


def main():
    inputs = Path(__file__).resolve().parents[1] / 'inputs'
    spec = json.loads((inputs / 'C1.json').read_text(encoding='utf-8-sig'))
    row = spec['rows'][0]
    model = dict(ab=1, ah=1, S=0, S1=0, K=0, left=['fixed', 'fixed'], right=[0, 0],
                 bodyL=[0, 0, 0], bodyR=[row['mu'], row['gamma'], row['delta']])
    target, atol = q(row['target'][0]), q(spec['atol'])
    require(target == Q('0.850678') and atol == Q('0.0000005') and row['n'] == 30,
            "unexpected Table 1 example")
    original = audit_window(model, 30, target, atol)
    shifted = audit_window(model, 30, target + Q(1, 10000), atol)
    require(original['compatible'] and not shifted['compatible']
            and shifted['finite_inside'] == 0 and shifted['continuum_counts'] == [[1, 1], [1, 1]],
            "unexpected first-mode result")

    # Artificial mass perturbation only. The mass form increases with mu.
    sample = json.loads((inputs / 'CHANGE_sample.json').read_text(encoding='utf-8-sig'))
    require(len(sample['models']) == 4, "unexpected number of artificial cases")
    for m in sample['models'].values():
        mu = q(m['bodyR'][0])
        require(Q('0.6671') <= mu <= Q('0.9173') and m['bodyR'][1:] == [0, 0]
                and m == dict(ab=1.5, ah=1.5, S='405/8', S1=0, K=0, left=[1, 1],
                              right=[100, 100], bodyL=[0, 0, 0], bodyR=m['bodyR']),
                "unexpected artificial model")
    degree = captest(18, Q('13.2'), Q('0.6671'))
    require(degree == 9, "upper-bound regression")
    print(json.dumps(dict(table1_first=original, synthetic_shift=shifted,
                          artificial_mass_family=dict(trial_degree=degree, lambda5_below=13.2)),
                     indent=2))


if __name__ == '__main__':
    main()
