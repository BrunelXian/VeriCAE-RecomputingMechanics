"""Physical inputs only. The ordered mapping to the publication is frozen in EXT.json."""
from fractions import Fraction as Q


def model(*, ab=1, ah=1, S=0, S1=0, K=0, left=(0,0), right=(0,0),
          bodyL=(0,0,0),bodyR=(0,0,0)):
    """Springs are (translation,rotation), bodies (mass ratio, gyration, eccentricity)."""
    return dict(ab=ab,ah=ah,S=S,S1=S1,K=K,left=list(left),right=list(right),
                bodyL=list(bodyL),bodyR=list(bodyR))


def cases():
    rigid=('fixed','fixed')
    pin=('fixed',0)
    groups=[]
    def add(tab,params,modes=3,variant='primary'):
        number=1+sum(g['table']==tab and g['variant']==variant for g in groups)
        groups.append(dict(table=tab,group=number,variant=variant,params=params,modes=modes,
                           unit='Omega' if tab==5 else 'lambda'))
    for L,R in [(rigid,rigid),(pin,pin),(rigid,(0,0))]:
        for slope in [0,4,100]:
            add(3,model(left=L,right=R,S=10,S1=slope))
    for load,mu,kr in [(10,0.4,5),(10,0.2,1.25),(2,1,0.2)]:
        add(4,model(left=('fixed',kr),right=(10,0),S=load,bodyR=(mu,0,0)),5)
    for mu in [0,1]:
        for k in [1,5,10]:
            add(5,model(left=rigid,K=k,bodyR=(mu,0,0)),5)
    for gamma in [0,0.3,0.6]:
        for a in [1.2,2]:
            for mu in [0.2,0.6,1,2]:
                add(6,model(ab=a,ah=a,right=rigid,bodyL=(mu,gamma,0)))
    for d in [0.4,0.6]:
        for kt,gamma in [('fixed',0.6),('fixed',0.8),('fixed',1),(1,0.6)]:
            for kr in [0.1,1,10]:
                add(7,model(ab=1.1,ah=1.1,right=(kt,kr),bodyL=(1,gamma,d)))
    for branch in ['primary','literal']:
        for b,h,kt,mu,sr in [(1.5,1.5,1,0.8,10),(1,'2/3',100,1,2)]:
            s=str(Q(str(b))*Q(str(h))**3*sr) if branch=='primary' else sr
            for l,r in [(0,1),(0.1,10),(1,100),(10,1000),(100,10000),(1000,'fixed')]:
                add(8,model(ab=b,ah=h,left=(kt,l),right=(100,r),S=s,bodyR=(mu,0,0)),5,branch)
    for k,s in [(0,0),(5,0),(5,-1)]:
        add(9,model(ab=0.9,ah=0.9,K=k,S=s,left=rigid),5)
    return groups
