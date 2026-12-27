"""Frozen per-observable regression assertions. Never read from numerical kernels."""
from decimal import Decimal as D
from hashlib import sha256
from .dispatch import read,parse_numeric,write
from .hatchery import canonical
from pathlib import Path
from .edition import STUDY_ID


# Freeze the decoded reference inputs, not whitespace or platform line endings.
# These digests apply only to RUN_DEMO. Commands that import new cases stay independent.
LOCKS={
    'B01':'242f88e52571978e880e6bd3f874a1ff3cb1c02efabf2ea376b1da5ffaf83da1',
    'B02':'04e1a339ab64aa4b405ffd14d6dd856006cb72b2e18485ead23efad9996d83a5',
    'C1':'0a46545673f5075d5314318cbd3a4a0c9a074f03ab605ae546d6609a4ffa3d27',
    'C2':'cac949bb53cc72081a2a96b86944a211c6fa8ee3245a3d773baca5929092fb32',
    'C3':'0de84010bf576350e5876148413f52335c825bf06648c88a8adeb438f1040963',
    'decisions':'116a8b89c9ae01e59d7affdf4b15660d0584f2e29314267e5c92576ee1cd90f3',
}
SCAN_LOCK='5257a02e79477777b8346e2e39de93535630437a066e82c331bf6d3bd5fbdd0e'


def fingerprint(obj):
    return sha256(canonical(obj).encode('utf8')).hexdigest()


def demo_inputs(folder,out):
    data,records={},{}
    for k,sha in LOCKS.items():
        record=records[k]=dict(expected=sha,matched=False)
        try:
            raw=(Path(folder)/(k+'.json')).read_bytes()
            record['bytes_sha256']=sha256(raw).hexdigest()
            data[k]=parse_numeric(raw.decode('utf-8-sig'))
            actual=fingerprint(data[k])
            record.update(observed=actual,matched=actual==sha)
        except (ValueError,OSError,ArithmeticError) as exc:
            record['error']=str(exc)
    bad=[k for k,r in records.items() if not r['matched']]
    write(out,dict(study_id=STUDY_ID,scope=f'decoded {STUDY_ID} demo fixtures',files=records,changed=bad))
    if bad:
        raise ValueError('fixed demo inputs changed: '+', '.join(bad)+
                         '. Use src.cli import for a new case. See '+str(out))
    return data


def assess(results,locked=None,protocols=None):
    if locked is None:
        locked=read(Path(__file__).resolve().parents[1]/'inputs/decisions.json')
    tests=[]
    for claim,records in locked['rows'].items():
        received=results[claim]['measures']
        if len(records)!=len(received):
            raise ValueError('unexpected result count '+claim)
        protocol=protocols[claim] if protocols else read(Path(__file__).resolve().parents[1]/('inputs/'+claim+'.json'))
        groups=[row.get('extension',False) for row in protocol['rows'] for _ in row['target']]
        for item,r,ext in zip(records,received,groups,strict=True):
            identity=all(item[k]==r[k] for k in ('mu','gamma','delta','n','mode','reference'))
            ok=(identity and r.get('extension') is ext and abs(D(item['center'])-D(str(r['observed'])))<=D(locked['atol'])
                and item['ok'] is r['ok'])
            tests.append(dict(claim=claim,mode=r['mode'],mu=r['mu'],delta=r['delta'],same=ok))
    return tests


def scans(scan_fn,data=None):
    if data is None:
        data=read(Path(__file__).resolve().parents[1]/'inputs/C3.json')
    checks=[]
    for n in [10,20,30]:
        rows=[dict(mu=1,gamma=1,delta=r['delta'],n=n,target=r['n'+str(n)]) for r in data['rows']]
        records=scan_fn(dict(rows=rows,atol=data['atol']),n-1,n+1)
        for r in records:
            checks.append(dict(n=n,delta=r['delta'],mode=r['mode'],observed=r['printed'],
                intervals={p:x['finding'] for p,x in r['checks'].items()}))
    return checks
