"""Link original first-mode plots and candidate profiles; no fitted offsets."""
import argparse
import csv
from decimal import Decimal as D
from pathlib import Path
from .dispatch import digest,now,read,write
from .surface import Hatchery,NAMES,COLUMNS,positions,jobs,coordinates
from .digitize import export_csv,project,ZRANGE


def evaluate(base,plot):
    cal=read(plot/'calibration.json')
    if (digest(plot/'grid.csv')!=cal['points'] or
        digest('inputs/plot_points.json')!=cal['source'] or
        not all(s['frame_check'] for s in cal['stats'])):
        raise ValueError('recheck source and frame')
    frames={str(s['figure']):s for s in cal['stats']}
    with (plot/'grid.csv').open(encoding='utf-8-sig') as f:
        ref={(row['figure'],int(row['i']),int(row['j'])):row for row in csv.DictReader(f)}
    profiles=[]
    anchors={}
    order=read(base/'order.json')
    with Hatchery(base) as h:
        for task,k,level,pts in jobs(order['names'],1):
            answer=h.result(task)
            data=answer['values']
            if (answer['status']!='done' or data['columns']!=list(COLUMNS) or
                    data['key']!=k or [(t[0],t[1]) for t in data['data']]!=pts):
                raise ValueError('incomplete profile')
            anchors[task]=answer['evidence']['raw_sha256']
            for i,j,lo,hi,n,*signs in data['data']:
                profiles.append((k,i,j,lo,hi))
    return comparison(ref,frames,profiles),anchors


def comparison(ref,frames,profiles):
    out=[]
    for k,i,j,lo,hi in profiles:
        row=ref[k[0],i,j]
        vmin,vmax=map(D,[row['lo_plot'],row['hi_plot']])
        a,b=map(D,[lo,hi])
        if a>=vmin and b<=vmax:
            decision='compatible'
        elif a>vmax or b<vmin:
            decision='difference'
        else:
            decision='unresolved'
        v=(a+b)/2
        z0,z1=ZRANGE[int(k[0])]
        length=110 if k[0]=='6' else 100
        x,y=coordinates('6A' if k in ('600','610','601','611') else k,i,j)
        proj=project(frames[k[0]]['coefficients'],i/length,j/length,(float(v)-z0)/(z1-z0))
        out.append(dict(profile=k,i=i,j=j,x=x,y=y,observed=str(v),lo=lo,hi=hi,plot=row['lambda_plot'],
                   plot_lo=row['lo_plot'],plot_hi=row['hi_plot'],diff=str(v-D(row['lambda_plot'])),
                   dy_pt=proj[1]-float(row['y_pt']),decision=decision))
    return out


def statistics(rows):
    stats=[]
    for k in sorted({r['profile'] for r in rows}):
        part=[r for r in rows if r['profile']==k]
        worst=max(part,key=lambda r:abs(D(r['diff'])))
        stats.append(dict(profile=k,points=len(part),compatible=sum(r['decision']=='compatible' for r in part),
                difference=sum(r['decision']=='difference' for r in part),
                unresolved=sum(r['decision']=='unresolved' for r in part),
                max_abs_difference=str(abs(D(worst['diff']))),
                point=[worst['i'],worst['j']],max_abs_dy_pt=max(abs(r['dy_pt']) for r in part)))
    return stats


def save(base,plot,dest):
    rows,proof=evaluate(base,plot)
    stats=statistics(rows)
    dest.mkdir(parents=True,exist_ok=False)
    out=dest/'comparison.csv'
    export_csv(out,rows)
    write(dest/'summary.json',dict(at=now(),run=base.name,script=digest(__file__),table=digest(out),
                raw=proof,plot=digest(plot/'calibration.json'),stats=stats))
    for s in stats:
        print(s)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run',type=Path,default='runs/P01/mesh01')
    p.add_argument('--plot',type=Path,default='runs/P01/figures/reading01')
    p.add_argument('--save',type=Path,required=True)
    a=p.parse_args()
    save(a.run,a.plot,a.save)
