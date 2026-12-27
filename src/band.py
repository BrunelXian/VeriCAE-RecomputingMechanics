"""A one-sided physical screen for selected positive roots of finite series.

Every width, height and load is interpreted as an exact decimal or rational.
No eigenvalues, printed targets or empirical cutoff enter the upper bound.
"""
from collections import Counter
from fractions import Fraction as Q
from itertools import combinations
from .hatchery import canonical
from .isolation import bounds
from .ordercheck import unpack
from .ledger import require

MODELS='inputs/BAND_models.json'
POWER=32**4


def number(value):
    return Q(str(value))


def stability(params):
    """Check positive mass and eliminate linear fields of zero stiffness."""
    p=params
    b,h=map(number,(p['ab'],p['ah']))
    s,d,k=map(number,(p['S'],p['S1'],p['K']))
    require(b>0 and h>0 and k>=0,'invalid section or foundation')
    for tip in ('bodyL','bodyR'):
        mu,gamma,delta=map(number,p[tip])
        require(mu>=0 and gamma>=0,'negative mass or gyration ratio')
    constraints=[]
    for edge,pos in [('left',0),('right',1)]:
        for value,row in zip(p[edge],[(1,pos),(0,1)],strict=True):
            require(value=='fixed' or number(value)>=0,'negative spring')
            if value=='fixed' or number(value)>0:
                constraints.append(row)
    if k>0:
        constraints.extend([(1,0),(0,1)])
    if min(s,s+d)<0:
        # int u'^2 <= 5 u'(0)^2 + (5/8) int u''^2 by Young and Cauchy.
        load=-min(s,s+d)
        left=p['left'][1]
        require(min(1,b)*min(1,h)**3>load*Q(5,8) and
                (left=='fixed' or number(left)>5*load),'compression beyond this bound')
        certificate='left slope and curvature'
    else:
        if max(s,s+d)>0:
            constraints.append((0,1))
        certificate='nonnegative tension'
    require(any(a*d!=b*c for (a,b),(c,d) in combinations(constraints,2)),'rigid field not excluded')
    return certificate


def integral(*polys):
    """Integrate a product of polynomials in ascending order over 0..1."""
    z=[Q(1)]
    for poly in polys:
        more=[Q(0)]*(len(z)+len(poly)-1)
        for i,a in enumerate(z):
            for j,b in enumerate(poly):
                more[i+j]+=a*b
        z=more
    return sum(x/(i+1) for i,x in enumerate(z))


def bubble(params,rank):
    """On each cell take t²(1−t)². Value and slope vanish at both cell endpoints."""
    require(type(rank) is int and rank>0,'invalid mode')
    n=rank
    f=[0,0,1,-2,1]
    g=[0,2,-6,4]
    r=[2,-12,12]
    w=integral(f,f)
    rows=[]
    for i in range(n):
        def line(a,d):
            return [a+d*i/n,d/n]
        width=line(1,number(params['ab'])-1)
        height=line(1,number(params['ah'])-1)
        axial=line(number(params['S']),number(params['S1']))
        # The common Jacobian 1/n cancels. Derivatives supply n² and n⁴.
        mass=integral(width,height,f,f)
        bend=n**4*integral(width,height,height,height,r,r)
        tension=n**2*integral(axial,g,g)
        foundation=number(params['K'])*w
        require(mass>0 and bend+tension+foundation>0,'inadmissible test field')
        rows.append((bend+tension+foundation)/mass)
    return rows


def screen(pair,ceiling):
    a,b=pair
    require(0<=a<=b,'incorrect root enclosure')
    if a>ceiling:
        return 'excluded'
    return 'open' if b<=ceiling else 'unresolved'


def ceiling_text(z):
    x=bounds((z,z),'lambda',8)[1]
    whole,fraction=divmod(int(x*10**8),10**8)
    return f'{whole}.{fraction:08d}'


def analyze(model_key,raw,extra,records,details,selected):
    model=raw['model']
    proof=stability(model['params'])
    scale=raw['scale']
    require(raw['searched_up_to']==POWER and scale==1<<extra['bits'] and not raw['notes'],'input range')
    require(canonical(model)==canonical(extra['model']) and extra['total']==len(raw['rows']),'model drift')
    growth={r['p']:r for r in extra['checked']}
    require(len(growth)==len(extra['checked']),'duplicate extension')
    horizon={}
    for p,degree,tag,status,pairs in raw['rows']:
        more=[]
        if status=='few':
            ext=growth.pop(p)
            more=ext['additional']
            require(ext['sha256']==tag and ext['before']==len(pairs) and ext['after']==len(pairs)+len(more)
                    and ext['after']<=model['modes'],'bad extension')
        else:
            require(status=='full' and len(pairs)==model['modes'],'missing prefix')
        require(all(b<=POWER*scale for a,b in pairs) and all(a>=POWER*scale for a,b in more),'wrong window')
        require(all(0<=a<=b<=a+1 for a,b in pairs+more),'interval precision')
        require(all(a[1]<b[0] for a,b in zip(pairs+more,(pairs+more)[1:])),'root overlap')
        horizon[p]=(tag,pairs,more)
    require(not growth and list(horizon)==list(range(raw['first'],raw['last']+1)),'missing degree')
    for rank in range(1,model['modes']+1):
        trial=bubble(model['params'],rank)
        cap=max(trial)
        upper=ceiling_text(cap)
        data=unpack(raw,rank)
        first=min((p for p,r in data.items() if r['small']),default=None)
        hits=Counter()
        choice={}
        for p,(tag,pairs,more) in horizon.items():
            location='inside' if len(pairs)>=rank else ('outside' if len(pairs+more)>=rank else 'missing')
            if location=='missing':
                hits['missing']+=1
                continue
            u,v=(pairs+more)[rank-1]
            pred=screen((Q(u,scale),Q(v,scale)),cap)
            hits[location+'_'+pred]+=1
            if pred!='open' or location=='outside' or p in (first,raw['last']):
                row=dict(model=model_key,table=model['table'],group=model['group'],mode=rank,p=p,
                         window=location,screen=pred,z_lower=u,z_upper=v,scale=scale,
                         z_ceiling=str(cap),lambda_ceiling=upper,polynomial=tag)
                if pred!='open' or location=='outside':
                    details.append(row)
                if p in (first,raw['last']):
                    choice[p]=row
        for rule,p in [('first',first),('last',raw['last'])]:
            selected.append(dict(model=model_key,table=model['table'],group=model['group'],mode=rank,rule=rule,
                        p=p,window=choice.get(p,{}).get('window','missing'),
                        screen=choice.get(p,{}).get('screen','missing'),z_ceiling=str(cap)))
        records.append(dict(model=model_key,table=model['table'],group=model['group'],mode=rank,
                stability=proof,quotients=' '.join(map(str,trial)),z_ceiling=str(cap),lambda_ceiling=upper,
                cap_below_32=cap<POWER,**{k:hits[k] for k in ('inside_open','inside_excluded','inside_unresolved',
                       'outside_open','outside_excluded','outside_unresolved','missing')}))
