"""Physical series and independently indexed printed targets for the nine tables."""
from pathlib import Path
from .cases import cases,model
from .dispatch import read

ROOT=Path(__file__).resolve().parents[1]


def groups():
    models=[]
    for table in (1,2):
        for i,r in enumerate(read(ROOT/f'inputs/C{table}.json')['rows'],1):
            m=model(left=('fixed','fixed'),bodyR=(r['mu'],r['gamma'],r['delta']))
            models.append(dict(table=table,group=i,unit='lambda',modes=len(r['target']),
                               variant='primary',params=m))
    return models+[c for c in cases() if c['variant']=='primary']


def targets():
    out={}
    for table in (1,2):
        for i,r in enumerate(read(ROOT/f'inputs/C{table}.json')['rows'],1):
            for j,v in enumerate(r['target'],1):
                out[table,i,j]=f'{v:.6f}'
    for row in read(ROOT/'inputs/targets.json')['rows']:
        key=tuple(int(row[k]) for k in ('table','group','mode'))
        if key in out:
            raise ValueError('duplicate table target')
        out[key]=row['printed']
    if {(g['table'],g['group'],j) for g in groups() for j in range(1,g['modes']+1)}!=out.keys():
        raise ValueError('missing table targets')
    return out


def n_for(table,group):
    if table==1:
        return [10,20,30]
    if table==2:
        return [(46,42,39)[group-1]]
    if table==3:
        return [(43,43,49)[(group-1)%3]]
    if table==4:
        return [(47,43,47)[group-1]]
    return []
