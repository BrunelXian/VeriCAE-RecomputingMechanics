"""A fresh offline run. Never modifies an archived study or calls a model API."""
import copy
import os
from pathlib import Path
import secrets
import sys
import time
from uuid import uuid4
from .dispatch import digest, read, write, now
from .study import create_static,create_spectrum,create_heat,work_ready,react,reconcile,seal
from .series import scan
from .beam import solve, compare_field
from .interruption import demonstrate
from .regression import assess,scans,demo_inputs,fingerprint,SCAN_LOCK
from .summary_view import render
from .edition import STUDY_ID

ROOT=Path(__file__).resolve().parent.parent


def start(root,spec,mode,run=None,model=None):
    if mode=='beam':
        if model is None:
            model=dict(params=spec['params'],n=spec['n'])
        return create_static(root,spec,model,run)
    if model is not None:
        raise ValueError('custom model option applies only to beam')
    if mode=='heat':
        return create_heat(root,spec,run)
    if mode=='spectrum':
        return create_spectrum(root,spec,run)
    raise ValueError('unknown case handler')


def static_group(base,case,name,rotate=False):
    model=dict(params=case['params'].copy(),n=case['n'])
    p=model['params']
    if rotate:
        p['b'],p['h']=p['h'],p['b']
    with start(base,case,'beam',name,model) as h:
        write(h.base/'control/injection.json',dict(at=now(),swapped=rotate,mode='known controlled test'))
        write(h.base/'initial.json',h.snapshot())
        work_ready(h)
        triggered=react(h)
        if triggered:
            write(h.base/'after.json',h.snapshot())
            work_ready(h)
            reconcile(h)
        status=h.snapshot()['status']
        raw=h.result('solve')['values']
        field=compare_field(case['params'],raw)
        write(h.base/'field.json',field)
        data=dict(path=h.base.relative_to(base).as_posix(),status=status,trigger=triggered,
            measures=h.result('compare')['values'],snapshot=seal(h),
            midpoint_max_mm=field['max_abs_mm'],checks=h.verify())
        if status.get('recheck')=='done':
            data.update(corrected=h.result('recheck')['values'],diagnosis=h.result('inquiry')['values'],
                        inputs=h.result('inspect')['values'])
        return data


def run_demo(root='runs',include_crash=True):
    started=now()
    start_clock=time.perf_counter()
    root=Path(root).resolve()
    batch='demo-'+started[:19].replace('-','').replace(':','')+'-'+uuid4().hex[:8]
    base=root/batch
    base.mkdir(parents=True,exist_ok=False)
    print('VeriCAE |',STUDY_ID,'|',base,flush=True)
    print('Fixed inputs are reproducible. Each batch adds a new random case. No native agents are launched.',flush=True)
    summary=dict(study_id=STUDY_ID,batch=batch,started=started,executor='deterministic local recomputation',
                 python=sys.version,source={s.name:digest(s) for s in (ROOT/'src').glob('*.py')})
    locked=demo_inputs(ROOT/'inputs',base/'input-check.json')
    cases={k:locked[k] for k in ('B01','B02','C1','C2')}
    summary['input_check']=dict(verified=len(locked),sha256=digest(base/'input-check.json'))
    print('Frozen inputs checked:',len(locked),flush=True)
    write(base/'order.json',dict(study_id=STUDY_ID,batch=batch,started=started,cases=cases,trigger='measured discrepancies only'))
    beam_case=cases['B01']
    normal=static_group(base,beam_case,'normal')
    control=static_group(base,beam_case,'control',rotate=True)
    variant=copy.deepcopy(beam_case)
    variant['params'].update(q=(1300+secrets.randbelow(401))/1000,h=(4200+secrets.randbelow(601))/100)
    variant.update(frozen=now(),source='new local random input after first solve')
    changed=static_group(base,variant,'variant')
    summary['beam']=dict(normal=normal,control=control,changed=changed,generated=variant)
    check=not any(g['checks'] for g in [normal,control,changed])
    check &= (not normal['trigger'] and normal['status']['compare']=='done'
              and not changed['trigger'] and changed['status']['compare']=='done'
              and control['trigger'] and control['status']['compare']=='failed'
              and control['status'].get('recheck')=='done')
    for label,data in zip(('normal','control','new input'),(normal,control,changed)):
        print('B01',label,'tip %.9f mm'%data['measures']['tip']['observed'],
              'inquiry',data['trigger'],'first',data['status']['compare'],
              'recheck',data['status'].get('recheck','-'),flush=True)
    with start(base,cases['B02'],'heat','heat') as h:
        status=work_ready(h)
        summary['heat']=dict(status=status,measures=h.result('compare')['values'],snapshot=seal(h),checks=h.verify())
        check &= status['compare']=='done' and not summary['heat']['checks']
        print('B02 heat',status['compare'],flush=True)
    summary['modal']={}
    for claim in ['C1','C2']:
        with start(base,cases[claim],'spectrum',claim) as h:
            status=work_ready(h)
            records=h.result('compare')['values']
            total=len(records)
            passed=sum(r['ok'] is True for r in records)
            info=dict(status=status,measures=records,passed=passed,total=total,
                      max_error=max(r['error'] for r in records),snapshot=seal(h),checks=h.verify())
            summary['modal'][claim]=info
            print('P01',claim,f'{passed}/{total} at frozen tolerance; max error {info["max_error"]:.4g}',flush=True)
            check &= not info['checks'] and status['solve']=='done'
            check &= status['compare']==('done' if claim=='C1' else 'failed')
    # Regression of decisions against the frozen protocols. These tests never feed the solver.
    check &= [(r['passed'],r['total']) for r in summary['modal'].values()]==[(9,9),(9,15)]
    exact_checks=assess(summary['modal'],locked['decisions'],cases)
    summary['row_regression']=exact_checks
    check &= all(c['same'] for c in exact_checks)
    c3=scans(scan,locked['C3'])
    write(base/'P01/C3/intervals.json',c3)
    summary['C3_regression']=dict(rows=len(c3),expected=SCAN_LOCK,observed=fingerprint(c3))
    check &= summary['C3_regression']['observed']==SCAN_LOCK
    counts=[[sum(t['intervals'][str(p)]=='one' for t in c3 if t['n']==n)
             for p in (n-1,n,n+1)] for n in (10,20,30)]
    summary['C3_print_intervals']=counts
    check &= counts==[[0,9,3],[9,9,9],[9,9,9]]
    print('P01 C3 n=10 print intervals with a unique root, degree 9/10/11:',counts[0],flush=True)
    truncation=scan(cases['C2'])
    write(base/'P01/C2/degree-scan.json',truncation)
    summary['truncation']={k:sum(r[k]['finding']=='one' for r in truncation)
                           for k in ('literal','inclusive')}
    if include_crash:
        crash=demonstrate(base,beam_case,'recovery')
        summary['recovery']=read(crash/'recovery.json')
        check &= summary['recovery']['ok']
        print('Crash / fresh process:',summary['recovery']['attempts'],flush=True)
    summary.update(finished=now(),wall_seconds=time.perf_counter()-start_clock,
                   process_cpu_seconds=time.process_time(),workflow_ok=bool(check))
    write(base/'summary.json',summary)
    with (base/'index.html').open('x',encoding='utf8',newline='\n') as fp:
        fp.write(render(summary))
    print('Open fresh results:',base/'index.html',flush=True)
    print('Workflow regression', 'PASS' if check else 'FAIL',
          '| numerical failures retained in',base/'summary.json',flush=True)
    return base,summary
