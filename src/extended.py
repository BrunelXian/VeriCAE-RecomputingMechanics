"""Recompute the additional tables by physical group. Resumable between cases."""
import argparse
import csv
from decimal import Decimal as D
import time
from .study import *
from .cases import cases

ROOT=Path(__file__).resolve().parents[1]


def task_id(case):
    return f"t{case['table']}g{case['group']:02d}_{case['variant']}"


def setup(root,run):
    models=cases()
    protocol=read(ROOT/'inputs/EXT.json')
    h=Hatchery.create(root,protocol['paper'],run,protocol['claim'])
    orders=[]
    try:
        for model in models:
            key=task_id(model)
            h.put('m_'+key,model)
            orders.append(step(key,'ritz',f'表{model["table"]} 第{model["group"]}组 {model["variant"]}，包围前{model["modes"]}阶',['m_'+key]))
        h.plan(orders,'单工况单任务。表 8 追加同表头字面解释并列，不用拟合选分支。',cost='单核逐组，按需加密。')
        write(h.base/'protocol.json',protocol)
        write(h.base/'targets.json',read(ROOT/'inputs/targets.json'))
        write(h.base/'order.json',dict(at=now(),cases=models,source=digest(ROOT/'src/cases.py'),
              target_hash=digest(h.base/'targets.json'),protocol_hash=digest(h.base/'protocol.json')))
        return h
    except BaseException:
        h.close()
        raise


def compare_group(model,raw,lookup,atol):
    results=[]
    tab=model['table']
    group=model['group']
    trial=raw['trials'][-1]
    if model['params']!=raw['inputs'] or len(trial['roots'])!=model['modes']:
        raise ValueError('mismatched solution')
    for i,r in enumerate(trial['roots'],1):
        t=lookup[(tab,group,i)]
        if t['unit']!=r['unit'] or i!=r['mode']:
            raise ValueError('mismatched mode')
        ref=D(t['printed'])
        value=D(r['mid'])
        lo,hi=D(r['lo']),D(r['hi'])
        if r['certified'] and lo>=ref-atol and hi<=ref+atol:
            verdict='support'
        elif r['certified'] and (lo>ref+atol or hi<ref-atol):
            verdict='difference'
        else:
            verdict='unresolved'
        results.append(dict(table=tab,group=group,mode=i,variant=model['variant'],unit=r['unit'],
                            printed=t['printed'],observed=r['mid'],lo=r['lo'],hi=r['hi'],
                            error=str(abs(value-ref)),relative=str(abs(value/ref-1)) if ref else '',
                            initial=raw['initial'][i-1],cut=r['cut'],certified=r['certified'],verdict=verdict,
                            task=task_id(model)))
    return results


def summarize(h):
    order=read(h.base/'order.json')
    if digest(h.base/'protocol.json')!=order['protocol_hash'] or digest(h.base/'targets.json')!=order['target_hash']:
        raise ValueError('frozen comparison inputs changed')
    state=h.snapshot()
    if any(v not in ('done','failed') for v in state['status'].values()):
        raise ValueError('unfinished study')
    rows=read(h.base/'targets.json')['rows']
    lookup={tuple(int(t[k]) for k in ('table','group','mode')):t for t in rows}
    atol=D(str(read(h.base/'protocol.json')['atol']))
    tests=[]
    for model in order['cases']:
        raw=h.result(task_id(model))
        if not raw['values']:
            raise RuntimeError('empty results at '+task_id(model)+': '+str(raw['anomalies']))
        tests.extend(compare_group(model,raw['values'],lookup,atol))
    if len({(r['table'],r['group'],r['mode']) for r in tests if r['variant']=='primary'})!=len(rows):
        raise ValueError('comparison coverage')
    stats=[]
    for tab,variant in sorted({(r['table'],r['variant']) for r in tests}):
        subset=[r for r in tests if r['table']==tab and r['variant']==variant]
        peak=max(subset,key=lambda r:D(r['error']))
        stats.append(dict(table=tab,variant=variant,count=len(subset),
            support=sum(r['verdict']=='support' for r in subset),
            differences=sum(r['verdict']=='difference' for r in subset),
            unresolved=sum(r['verdict']=='unresolved' for r in subset),
            certified=sum(r['certified'] for r in subset),max_error=peak['error'],
            max_relative=str(max(D(r['relative']) for r in subset)),
            worst_group=peak['group'],worst_mode=peak['mode']))
    return tests,stats


def run(h,limit=None):
    began=time.perf_counter()
    while not limit or time.perf_counter()-began<limit:
        t=h.claim(seconds=120)
        if t is None:
            break
        work(h,t)
        if h.result(t['task'])['status']!='done':
            print('review',t['task'],h.result(t['task'])['anomalies'],flush=True)
    st=h.snapshot()['status']
    if 'ready' in st.values() or 'running' in st.values():
        return dict(processed=sum(s in ('done','failed') for s in st.values()),remaining=sum(s=='ready' for s in st.values()))
    tests,stats=summarize(h)
    if not (h.base/'summary.json').exists():
        with (h.base/'comparison.csv').open('x',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(tests[0]))
            w.writeheader()
            w.writerows(tests)
        write(h.base/'summary.json',dict(at=now(),stats=stats,cmd=sys.orig_argv,
              checks=h.verify(),comparison=digest(h.base/'comparison.csv'),
              last_session_seconds=time.perf_counter()-began,process_cpu_seconds=time.process_time(),
              snapshot=seal(h)))
    return stats


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',default='runs')
    p.add_argument('--run')
    p.add_argument('--resume')
    p.add_argument('--seconds',type=int)
    args=p.parse_args()
    with (Hatchery(args.resume) if args.resume else setup(args.root,args.run or 'ext-'+uuid4().hex[:10])) as h:
        print(h.base,flush=True)
        print(run(h,args.seconds),flush=True)
