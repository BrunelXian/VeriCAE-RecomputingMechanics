"""Cross-check the terminal inertia witnesses by a variational computation."""
import csv
from fractions import Fraction as F
from functools import lru_cache
from pathlib import Path
from . import ritz
from .cases import model
from .dispatch import read
from .ledger import require

ROOT=Path(__file__).resolve().parents[1]
ORIGIN=ROOT/'runs/P01/joint/end_inertia/out'


@lru_cache(None)
def blank(cut):
    return ritz.assemble(model(left=['fixed','fixed']),cut)


def system(a,b,c,cut):
    require(min(a,c,a*c-b*b)>=0,'not PSD')
    template=blank(cut)
    require(template['free']==2 and template['bw']>=1,'endpoint coordinates')
    # With the left side clamped, the first two basis functions carry exactly
    # u(1) and u′(1). The other end traces vanish. The tail is unchanged.
    mass=[row.copy() for row in template['M']]
    mass[0][0]+=a
    mass[1][0]+=b
    mass[1][1]+=c
    return dict(template,M=mass)


def rows(table):
    with (ORIGIN/table).open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def check_window(data,row,mode,target,half,cuts):
    lo,hi=map(F,(row['low'],row['high']))
    require(F(row['target'])==target and 0<lo<hi,'printed index')
    earlier=[]
    for cut in cuts:
        s=system(*data,cut)
        left=ritz.signature(s,lo,lower=True)
        right=ritz.signature(s,hi,lower=False)
        if left.count('-')<=mode-1 and right.count('-')>=mode:
            require(left.count('-')==mode-1 and right.count('-')==mode,'ordinal not isolated at this cut')
            break
        earlier.append([cut,left,right])
    else:
        raise ArithmeticError('unresolved trace '+row['name']+' '+str(mode)+' '+str(earlier))
    passed=target-half<=lo<=hi<=target+half
    require(passed or lo>target+half or hi<target-half,'cannot decide rounding window')
    require(passed==bool(int(row['passed'])),'rounding disagreement')
    return dict(name=row['name'],mode=mode,printed=row['target'],low=row['low'],high=row['high'],
                cut=cut,low_signature=left,high_signature=right,passed=int(passed),prior=earlier)


def coverage(witnesses):
    from itertools import combinations
    expected={(column,kind,''.join(item)) for column in 'ABC' for kind in 'DG' for count in range(1,6)
              for item in combinations('12345',count)}
    exclusions=read(ORIGIN/'exclusions.json')
    keys={(x['col'],x['kind'],x['modes']) for x in exclusions}
    counted=[]
    for r in rows('subsets.csv'):
        col,kind,modes=(r[p] for p in ('col','kind','modes'))
        expected.remove((col,kind,modes))
        available=[name for name,d in witnesses.items() if name.startswith(col) and
                   (kind=='G' or not d['off_diagonal']) and set(modes)<=set(d['passed'])]
        failed=[k for k in keys if k[0]==col and (kind=='D' or k[1]=='G') and set(k[2])<=set(modes)]
        require(bool(available)!=bool(failed) and bool(available)==bool(int(r['possible'])),
                'insufficient or conflicting witness for '+str(r))
        label=r['certificate']
        require((label in available if available else label in [''.join(x) for x in failed]),'unknown certificate '+label)
        counted.append(bool(available))
    require(not expected,'missing subset')
    return dict(covered=len(counted),feasible_witnesses=sum(counted),covered_by_exclusion=counted.count(False),
                core_exclusions=len(keys),scope='checks all constructive claims and combinatorial coverage only')
