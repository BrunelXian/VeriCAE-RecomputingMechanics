"""Retrospective stop decisions on the two finite series archives.

No weak-form target or published values participate in select(). Only after
writing all choices to disk is the comparison file opened.
"""
from collections import Counter
from fractions import Fraction as Q
from .ordercheck import unpack, EPS
from . import band,guard,ritz,screen


def select(raw,levels):
    model=raw['model']
    band.stability(model['params'])
    cache={}
    def get(n):
        if n not in cache:
            cache[n]=ritz.assemble(model['params'],n)
        return cache[n]
    results=[]
    for k in range(1,model['modes']+1):
        data=unpack(raw,k)
        tests=[]
        for p,v in data.items():
            if v['small']:
                decision,trace=guard.certify(v['omega'],EPS,k,levels,get)
                tests.append(dict(p=p,value=list(map(str,v['omega'])),decision=decision,trace=trace))
                if decision=='pass':
                    break
        results.append(dict(rank=k,tests=tests))
    return results


def assess(archive,models,refs):
    results=[]
    decisions=Counter()
    checks=Counter()
    initial=Counter()
    conflicts=[]
    for key,rows in archive.items():
        model=models[key]
        for row in rows:
            k=row['rank']
            tests=row['tests']
            r=refs[model['table'],model['group'],k,model['variant']]
            exact=tuple(v**(2 if model['unit']=='lambda' else 1) for v in r)
            observations=[]
            for trial in tests:
                decisions[trial['decision']]+=1
                for group in trial['trace']:
                    checks[group['cut']]+=len(group['queries'])
                rel,status,lo,hi=screen.classify(tuple(map(Q,trial['value'])),exact)
                observations.append(status)
                expected='pass' if status=='compatible' else ('too_high' if rel=='above' else 'too_low')
                if trial['decision']!='unknown' and status!='unresolved' and trial['decision']!=expected:
                    conflicts.append(dict(key=key,rank=k,p=trial['p'],actual=trial['decision'],expected=expected))
            p=tests[0]['p'] if tests else None
            q=tests[-1]['p'] if tests and tests[-1]['decision']=='pass' else None
            first=tests[0]['decision'] if tests else 'none'
            initial[first]+=1
            results.append(dict(model=key,table=model['table'],group=model['group'],rank=k,
                    first=p,initial=first,original_error=observations[0] if observations else None,
                    accepted=q,final_error=observations[-1] if q else None,extra=q-p if q else None,
                    candidates=len(tests),queries=sum(len(a['queries']) for t in tests for a in t['trace'])))
    accepted=[r for r in results if r['accepted']]
    shifted=[r for r in accepted if r['extra']]
    stats=dict(total=len(results),initial=dict(initial),decisions=dict(decisions),
               queries={str(n):c for n,c in checks.items()},conflicts=conflicts,accepted=len(accepted),
               extra_histogram={str(k):v for k,v in sorted(Counter(r['extra'] for r in shifted).items())},
               shifted=len(shifted),unconfirmed=[r for r in results if r['first'] and not r['accepted']],
               worst=max(accepted,key=lambda r:r['extra'],default=None),
               latest=max(accepted,key=lambda r:r['accepted'],default=None),
               confirmed=dict(Counter(r['final_error'] for r in accepted)))
    return results,stats
