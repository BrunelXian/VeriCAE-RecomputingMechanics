"""Blind field predictions versus an unrevealed FE holdout, with an analytic cross-check."""
import csv
from fractions import Fraction as Q
from .study import response
from .ledger import require
from .sensor import ALL,transfer,field,state,coeff_bounds,row_result

def decisions(given,exact,check_field):
    p=given['params']
    nom=state(p,None,None,{})
    ref=field(nom,p['L'])
    if check_field:
        measured=values(exact)
    else:
        L,q,b,h=(Q(str(p[k])) for k in ('L','q','b','h'))
        ref={'tip':ref['w16'],'force':q*L,'moment':q*L**2/2,'I':b*h**3/12}
        measured={k:Q(exact[k]) for k in ref}
    checks={k:row_result(measured[k],ref[k],given['atol'],given['rtol']) for k in ref}
    bad=[k for k,d in checks.items() if not d['ok']]
    return response(checks,'按名义梁容差核对全场' if check_field else '按最初端点四量判据核验',
                    'w mm, theta rad, force N, moment N mm, I mm^4',failed=bool(bad),anomalies=bad,
                    hypothesis='载荷扰动可保持端部数值不变而改变内部读数。',next_action='保留原判。两种范围分别核验。')


def values(exact,stride=1):
    return {k:Q(exact['displacements'][int(k[1:])*stride]['w_mm' if k.startswith('w') else 'theta_rad'])
            for k in ALL}


def predictions(path,ids,channels):
    out={k:{} for k in ids}
    with path.open(encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f):
            k=r['specimen']
            name=r['channel']
            require(k in out and name not in out[k] and name in ALL and name not in channels,'wrong forecast channel')
            lo,hi=Q(r['lo']),Q(r['hi'])
            require(lo<=hi,'reversed forecast')
            out[k][name]=[str(lo),str(hi)]
    require(all(set(v)==set(ALL)-set(channels) for v in out.values()),'missing predictions')
    return out


def blind(channels,data,forecasts,length):
    vals,bands=transfer(data,length)
    require(set(channels)==set(data) and bands.keys()==forecasts.keys(),'nominal sensor set changed')
    def strings(d):
        return {k:list(map(str,v)) for k,v in d.items()}
    return dict(solution=strings(vals),coefficients=strings(coeff_bounds(vals)),holdout=strings(bands),
                independent=forecasts)
