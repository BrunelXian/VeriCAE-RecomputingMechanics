"""Rebuild the finite n=26,27 example on pp. 102–104, separately from Table 8."""
from decimal import Decimal as D,localcontext
from fractions import Fraction as Q
from pathlib import Path
import argparse
import sys
from uuid import uuid4
from .dispatch import now,read,write,digest
from .cases import model
from .isolation import bounds,isolate,verdict,distance
from .taylor import Expansion,direct_wedge
from .study import Hatchery,record,response,step

ROOT=Path(__file__).resolve().parents[1]
TARGET='inputs/reference/wedge_print.json'


def inputs():
    return model(ah='2/3',S='16/27',left=(100,1),right=(100,100),bodyR=(1,0,0))


def show(x):
    with localcontext() as ctx:
        ctx.prec=20
        return str(D(x.numerator)/D(x.denominator))


def radius(s):
    return Q(10)**D(s).as_tuple().exponent/2


def check(box,s):
    return dict(printed=s,half_last=show(radius(s)),estimate=show(sum(box)/2),
        interval=[str(v) for v in box],verdict=verdict(box,s,radius(s)))


def plus(a,b):
    return a[0]+b[0],a[1]+b[1]


def times(a,b):
    v=[x*y for x in a for y in b]
    return min(v),max(v)


def enclose(p,x):
    r=(Q(0),Q(0))
    for v in reversed(p):
        r=plus((v,v),times(r,x))
    return r


def residual(c,root):
    """Absolute bounds on Eq. (67)..(70) residuals at C0=1."""
    def linear(weights):
        r=(Q(0),Q(0))
        for (lo,hi),v in zip(c,weights):
            r=plus(r,times((lo,hi),(v,v)))
        return r
    leftM=linear([0,-1,2])
    leftV=linear([100,-Q(16,27),-2,6])
    rightM=linear([j*(j-1)+100*j for j in range(len(c))])
    sh=linear([j*(j-1)*(j-2)-Q(3,2)*j*(j-1)-2*j-100 for j in range(len(c))])
    rightV=plus(sh,times(root,linear([Q(45,16)]*len(c))))
    return {str(k):show(max(abs(a),abs(b))) for k,(a,b) in enumerate([leftM,leftV,rightM,rightV],67)}


def mode(cols,rows,root,target):
    ma,_,mb,_=rows
    a,b=enclose(ma,root),enclose(mb,root)
    if b[0]<=0<=b[1]:
        raise ArithmeticError('normalization not certified')
    slope=times(a,(-1/b[0],-1/b[1]))
    c=[plus(enclose(u,root),times(slope,enclose(v,root))) for u,v in zip(*cols,strict=True)]
    checks=[dict(k=k,**check(r,s)) for k,(r,s) in enumerate(zip(c,target,strict=True))]
    diff=[max(abs(x-Q(s)) for x in v) for v,s in zip(c,target)]
    return dict(coefficients=checks,matched=sum(t['verdict']=='support' for t in checks),
                max_abs_upper=show(max(diff)),max_at=diff.index(max(diff)),
                uniform_error_upper=show(sum(diff)),bc_abs_upper=residual(c,root))


def rebuild(branch,params,printed=None):
    m=Expansion(params)
    result={}
    if branch=='printed':
        d=tuple(map(Q,printed['eq76']['coefficients']))
        dets=[(26,d,[])]
    else:
        cols=m.columns(26,negative_c5=(branch=='negative'))
        if branch=='derived':
            if cols!=direct_wedge(26):
                raise ArithmeticError('two recurrence forms disagree')
            result['direct_equal']=True
        result['columns']=[[[str(v) for v in p] for p in col] for col in cols]
        dets=m.determinants(cols,25)
    for p,d,rows in dets:
        roots=isolate(d,3,bits=100)
        result[str(p+1)]=dict(det=list(map(str,d)),rows=[list(map(str,v)) for v in rows],
             z=[list(map(str,pair)) for pair in roots])
    return result


def analyze(all_results,printed):
    result={}
    def extract(raw):
        return [tuple(map(Q,r)) for r in raw['z']]
    for label,raw in all_results.items():
        rec=dict()
        for n in (26,27):
            if str(n) not in raw:
                continue
            part=raw[str(n)]
            omega=printed['eq77' if n==27 else 'eq78']['Omega']
            rec[str(n)]=[check(bounds(v,'Omega',places=34),s) for v,s in zip(extract(part),omega)]
        if label!='printed':
            full=raw['27']
            rows=[tuple(map(Q,r)) for r in full['rows']]
            col=[[tuple(map(Q,v)) for v in c] for c in raw['columns']]
            reference=printed['mode1_after_eq79']['coefficients']
            first=extract(full)[0]
            rec['mode']=mode(col,rows,first,reference)
            rounded=Q(printed['eq77']['Omega'][0])**2
            rec['using_published_omega']=mode(col,rows,(rounded,rounded),reference)
            rec['det']= [dict(z_power=k,**check((Q(a),Q(a)),s)) for k,(a,s) in
                    enumerate(zip(full['det'],printed['eq76']['coefficients'],strict=True))]
            rec['C5_slope_term']=raw['columns'][1][5]
            rec['differences']=[]
            for a,b,s in zip(extract(raw['26']),extract(raw['27']),printed['eq79']['abs_Delta_Omega']):
                delt=distance(bounds(a,'Omega',34),bounds(b,'Omega',34))
                eps={k:('below' if delt[1]<Q(v) else 'above' if delt[0]>=Q(v) else 'unresolved')
                     for k,v in printed['epsilon'].items()}
                rec['differences'].append(dict(**check(delt,s),tolerance=eps))
        result[label]=rec
    vals=[(Q(s),Q(s)) for s in printed['mode1_after_eq79']['coefficients']]
    z=Q(printed['eq77']['Omega'][0])**2
    result['published_bc_abs']=residual(vals,(z,z))
    return result


def run(h):
    printed=read(ROOT/TARGET)
    if digest(ROOT/TARGET)!='839942ddf9d79ead83d851f3451fd551b60f4e11a0303fcaa45180f589ef7cf2':
        raise ValueError('transcription changed')
    h.put('model',inputs())
    h.put('printed',printed)
    protocol=[read(ROOT/'inputs'/f) for f in ['DEG.json','DEG_bounds.json']]
    write(h.base/'protocol.json',protocol)
    h.plan([step('derived','wedge','分别按式(71)和通式重建位移级数，并隔离前3个正根。',['model']),
        step('negative','wedge','只翻转式(75)的 C1 常数系数，继续通式递推。',['model']),
        step('printed','wedge','只用式(76)印刷系数。',['printed'])],
        '区分公式递推、符号敏感性和显示精度。后处理单列为比较。')
    while (t:=h.claim()) is not None:
        data=h.resolve(t)
        raw=rebuild(t['task'],data.get('model',inputs()),data.get('printed'))
        report=response(raw,'有理幂级数递推及正根隔离，z=Ω²。','dimensionless',
                    hypothesis='若 (75) 与递推式不一致，检验哪个符号能解释后续的行列式、根和振型。')
        record(h,t,report,[sys.executable,*sys.orig_argv[1:]],0)
    results={k:h.result(k)['values'] for k in ['derived','negative','printed']}
    report=analyze(results,printed)
    write(h.base/'summary.json',dict(at=now(),analysis=report,source=digest(ROOT/TARGET),checks=h.verify()))
    for k in results:
        q=report[k]
        print(k,[(n,[(r['estimate'],r['verdict']) for r in q[n]]) for n in ['26','27'] if n in q])
        if k!='printed':
            print('det',sum(r['verdict']=='support' for r in q['det']),
                  'deltas',[(r['estimate'],r['verdict']) for r in q['differences']])
            for z in ['mode','using_published_omega']:
                print(z,{f:v for f,v in q[z].items() if f!='coefficients'})
    print('printed residual',report['published_bc_abs'])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run')
    parser.add_argument('--root',default='runs')
    a=parser.parse_args()
    with Hatchery.create(a.root,'P01',a.run or 'wedge-'+uuid4().hex[:10],'DEG') as h:
        print(h.base)
        run(h)
