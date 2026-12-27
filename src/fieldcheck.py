"""Compare certified finite differences. Shared vertices are represented by integer ticks."""
import argparse
from collections import Counter
from decimal import Decimal as D
from fractions import Fraction as Q
from pathlib import Path
from .dispatch import digest,now,read,write
from .digitize import export_csv
from .newedge import chunks,axes,origin
from .surface import jobs,positions,NAMES,length,LEVELS,coordinates,COLUMNS,ROOT
from .hatchery import Hatchery

UNIT=10**10
LABELS={'2':('gamma_R','delta_R'),'3':('mu_R','gamma_R'),'4':('mu_R','S'),
        '5':('mu_L','gamma_L'),'6':('K_RL','K_TL'),'7':('S','K')}
EXPECTED={'2':(-1,-1),'3':(-1,-1),'4':(-1,1),'5':(-1,-1),'6':(1,1),'7':(1,1)}


def parse(key,row):
    i,j,lo,hi,n,z,a,b=row
    m=n+{'2':0,'3':0,'4':1,'5':1,'6':2,'7':0}[key[0]]
    if z!='+'*m or a!='+'*m or b.count('-')!=1 or b.count('+')!=m-1 or len(b)!=m:
        raise ValueError('invalid inertia signature')
    l,u=D(lo)*UNIT,D(hi)*UNIT
    if int(l)!=l or int(u)!=u or u-l!=2 or l<=0:
        raise ValueError('unexpected root interval')
    return int(l)+1


def tile(h,key,task,points,data):
    r=h.result(task)
    v=r['values']
    if (r['status']!='done' or v['columns']!=list(COLUMNS) or v['key']!=key
        or [tuple(x[:2]) for x in v['data']]!=points):
        raise ValueError('incomplete or mismatched tile')
    for row in v['data']:
        p=tuple(row[:2])
        if p in data:
            raise ValueError('duplicated vertex')
        data[p]=(parse(key,row),h.base.name+'/'+task)
    return r['evidence']['raw_sha256']


def load_grid(base,outer,shift,factor,corrected=True):
    data={k:{} for k in NAMES}
    audit={}
    with Hatchery(base) as h:
        for task,k,l,pts in jobs(maximum=factor):
            audit[h.base.name+'/'+task]=tile(h,k,task,pts,data[k])
        if factor==10 and h.verify():
            raise ValueError('mesh verification failed')
    if corrected:
        fresh={'6A':{},'6B':{}}
        with Hatchery(outer) as h:
            for task,x in chunks():
                k=x['key']
                pts=list(map(tuple,x['indices']))
                audit[h.base.name+'/'+task]=tile(h,k,task,pts,fresh[k])
            if h.verify():
                raise ValueError('extension verification failed')
        with Hatchery(shift) as h:
            if h.verify():
                raise ValueError('supplement verification failed')
            r=h.result('edges')
            audit[h.base.name+'/edges']=r['evidence']['raw_sha256']
            for item in r['values']:
                i,j=item['i']+10,item['j']+10
                if i>110 or j>110:
                    continue
                if origin('6A',i,j)!='shift' or (i,j) in fresh['6A']:
                    raise ValueError('overlap with supplementary batch')
                row=[i,j,item['lo'],item['hi'],item['cut'],item['zero'],item['lower_pivots'],item['upper_pivots']]
                fresh['6A'][i,j]=parse('6A',row),shift.name+'/edges'
        for k in fresh:
            original=data[k]
            # The two- and five-fold refinements share the coarse grid only.
            # Shift their union, not just the latest positions.
            for (u,v),record in original.items():
                i,j=u+10,v+10
                if max(i,j)>110:
                    continue
                if (i,j) in fresh[k] or axes(i,j)!=coordinates(k,u,v):
                    raise ValueError('log scale mismatch or duplicate')
                fresh[k][i,j]=record
            data[k]=fresh[k]
    for k,pts in data.items():
        missing=set(positions(k,factor))-pts.keys()
        if missing:
            raise ValueError('missing grid points '+k)
    return data,audit


def units(value):
    return f'{value/UNIT:.10f}'


def stats(k,n,values):
    """n intervals along either projected axis, values indexed in paper order."""
    gamma_zero=k in ('3','5')
    orient=-1 if k[0] in ('6','7') else 1
    move=EXPECTED[k[0]]
    axis=[]
    for d in (0,1):
        across=[]
        sign=Counter()
        for j in range(n+1):
            pts=[values[(i,j) if d==0 else (j,i)] for i in range(n+1)]
            across.append(abs(pts[-1]-pts[0]))
            for a,b in zip(pts,pts[1:]):
                diff=(b-a)*orient*move[d]
                if gamma_zero and d==1 and j==0:
                    if abs(b-a)>2:
                        raise ValueError('zero-mass degeneracy contradicted')
                    sign['flat']+=1
                else:
                    sign['expected' if diff>2 else 'opposite' if diff< -2 else 'overlap']+=1
        axis.append(dict(label=LABELS[k[0]][d],expected=move[d],segments=n*(n+1),
                         min=units(min(across)),max=units(max(across)),
                         mean=units(sum(across)/(n+1)),sum_ticks=sum(across),
                         counts={key:sign[key] for key in ('expected','opposite','flat','overlap')}))
    def direction(i,j,s):
        a=values[i,j]
        x=abs(values[i+s,j]-a)
        y=abs(values[i,j+s]-a)
        if gamma_zero and i==0:
            return 'x' if x>2 else '?'
        # Absolute differences each have radius <= 2 ticks; comparison uses 4 ticks.
        return 'x' if x-y>4 else 'y' if y-x>4 else '?'
    local=[]
    for s in (1,-1):
        seq=range(n) if s==1 else range(1,n+1)
        cells=[''.join(direction(i,j,s) for i in seq) for j in seq]
        cnt=Counter(''.join(cells))
        local.append(dict(step=s,x=cnt['x'],y=cnt['y'],overlap=cnt['?'],cells=cells))
    a,b=axis
    margin=a['sum_ticks']-b['sum_ticks']
    average_order='x' if margin>4*(n+1) else 'y' if margin< -4*(n+1) else '?'
    return dict(profile=k,intervals=n,axis=axis,average_order=average_order,local=local)


def evaluate(grid,factor):
    nstep=10//factor
    results=[]
    for k in NAMES:
        n=length(k)//nstep
        values={(i,j):grid[k][i*nstep,j*nstep][0] for i in range(n+1) for j in range(n+1)}
        q=stats(k,n,values)
        results.append(q)
    return results


def crosscheck(grid,factor):
    # At mu=delta=1 Fig. 2 and Fig. 3 must give the same lambda for all shared gamma.
    rows=[]
    for position in range(0,101,10//factor):
        left=grid['2'][position,50][0]
        right=grid['3'][50,position][0]
        rows.append(dict(gamma=str(Q(position,50)),fig2=units(left),fig3=units(right),
                         tick_distance=abs(left-right),overlap=abs(left-right)<=2))
    return rows


def save(folder,base,outer,shift,factor,original):
    grid,raw=load_grid(base,outer,shift,factor,not original)
    summary={x:evaluate(grid,x) for x in LEVELS if x<=factor}
    shared=crosscheck(grid,factor)
    folder.mkdir(parents=True,exist_ok=False)
    forms=[]
    output=[]
    for k in NAMES:
        for i,j in positions(k,factor):
            value,source=grid[k][i,j]
            xy=axes(i,j) if k[0]=='6' and not original else coordinates(k,i,j)
            output.append(dict(profile=k,i=i,j=j,x=xy[0],y=xy[1],lambda_lo=units(value-1),
                               lambda_hi=units(value+1),source=source))
    for x,results in summary.items():
        for result in results:
            m,l=result['local']
            a,b=result['axis']
            forms.append(dict(key=result['profile'],factor=x,n=result['intervals'],
                x=a['label'],y=b['label'],mean_x=a['mean'],mean_y=b['mean'],mean_order=result['average_order'],
                a_min=a['min'],a_max=a['max'],b_min=b['min'],b_max=b['max'],
                wrong_x=a['counts']['opposite'],wrong_y=b['counts']['opposite'],
                flat_x=a['counts']['flat'],flat_y=b['counts']['flat'],
                uncertain_x=a['counts']['overlap'],uncertain_y=b['counts']['overlap'],
                x_stronger=m['x'],y_stronger=m['y'],unknown=m['overlap'],
                x_stronger_reverse=l['x'],y_stronger_reverse=l['y'],unknown_reverse=l['overlap']))
    for name,rows in [('vertices',output),('ranking',forms),('intersection',shared)]:
        export_csv(folder/(name+'.csv'),rows)
    write(folder/'summary.json',dict(at=now(),program=digest(__file__),factor=factor,corrected=not original,
        size=len(output),source=raw,unit_tick='1e-10 lambda',axis_pass=all(r['overlap'] for r in shared),
        shared_lines=shared,hashes={f.name:digest(f) for f in folder.glob('*.csv')},levels=summary))
    print('points',len(output),'shared',sum(r['overlap'] for r in shared),len(shared))
    for r in forms[-len(NAMES):]:
        print(*(r[f] for f in ['key','mean_x','mean_y','wrong_x','wrong_y','x_stronger','y_stronger','unknown']))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--save',dest='folder',type=Path,required=True)
    p.add_argument('--base',type=Path,default='runs/P01/mesh01')
    p.add_argument('--outer',type=Path,default='runs/P01/outer01')
    p.add_argument('--shift',type=Path,default='runs/P01/shift01')
    p.add_argument('--factor',type=int,choices=LEVELS,default=10)
    p.add_argument('--original',action='store_true')
    save(**vars(p.parse_args()))
