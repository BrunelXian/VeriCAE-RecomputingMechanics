"""Run predeclared interventions on observationally similar benchmark models."""
import argparse
import csv
from pathlib import Path
import sys
from uuid import uuid4
from .dispatch import now,digest,read,write
from . import beam,heat,study
from .ledger import require
from .assessment import evaluate

ROOT=Path(__file__).resolve().parents[1]


def observables(physics,params):
    if physics=='heat':
        a,b,c=heat.reference(params)['profile_K']
        return {'mid':a+b/2+c/4,'end':a+b+c,'area':''}
    y=beam.reference(params)['tip']
    return {'mid':y*17/48,'end':y,'area':params['b']*params['h']}


def experiment(root,config,phase,protocol):
    physics={'B01':'beam','B02':'heat'}[config['case']]
    n=config['extra_mesh'] if phase=='mesh' else config['n']
    params={**protocol['params'],**config['base']}
    if phase=='source':
        params.update(config['intervene'])
    label=config['name']+'_'+phase
    case=dict(protocol,n=n,params=params,frozen=now(),source='AMB v1 '+label,
              justification='保留原 B01 或 B02 的逐量判据。网格和参数依 AMB 修订。')
    model=dict(n=n,params=params)
    variant=dict(model,params={**params,**config['alternate']})
    h=(study.create_heat(root,case,label) if physics=='heat' else study.create_static(root,case,model,label))
    with h:
        study.work_ready(h)
        before=evaluate(h)
        require(before['verified_against_protocol'],'baseline check')
        write(h.base/'nominal.json',before)
        affected=h.put('model',variant,'change only assigned model under frozen observation protocol')
        require(set(affected)=={'solve','compare'},'unexpected invalidation')
        study.work_ready(h)
        after=evaluate(h)
        write(h.base/'alternate.json',after)
        check,=after['comparisons']
        require(check['matched_inputs'] is False and not after['verified_against_protocol'],'misleading agreement')
        scores=h.result('compare')['values']
        mismatches=[key for key,item in scores.items() if not item['ok']]
        trajectory=h.snapshot()
        counts={k:sum(a['task']==k for a in trajectory['attempts']) for k in trajectory['tasks']}
        require(counts==dict(reference=1,solve=2,compare=2),'unexpected attempts')
        require(not h.verify(trajectory),'ledger failed')
        truth,candidate=observables(physics,params),observables(physics,variant['params'])
        expected=(config['mesh_expected'] if phase=='mesh' else config['expected'][int(phase=='source')])
        return dict(run=config['case']+'/'+label,phase=phase,n=n,numerical_pass=check['numerical_pass'],
                    verdict=check['verdict'],expected_observation_pass=expected,
                    matched_expectation=check['numerical_pass'] is expected,
                    fields_outside=' '.join(mismatches),unit='K' if physics=='heat' else 'mm',
                    mid_ref=truth['mid'],mid_model=candidate['mid'],end_ref=truth['end'],end_model=candidate['end'],
                    area_ref_mm2=truth['area'],area_model_mm2=candidate['area'],
                    model_input=check['solver_input']['path'],comparison=check['compare_result'],
                    original=digest(h.base/'nominal.json'),modified=digest(h.base/'alternate.json'))


def run(root):
    order=ROOT/'inputs/AMB.json'
    rule=read(order)
    root=Path(root)
    root.mkdir(parents=True,exist_ok=False)
    for path,sha in rule['reference'].items():
        require(digest(ROOT/path)==sha,'reference changed')
    write(root/'order.json',dict(at=now(),protocol=digest(order),version=rule,
          source=digest(__file__),command=[sys.executable,*sys.orig_argv[1:]]))
    rows=[]
    for config in rule['variants']:
        protocol=read(ROOT/'inputs'/(config['case']+'.json'))
        for phase in ('initial','mesh','source'):
            rows.append(experiment(root,config,phase,protocol))
    with (root/'comparisons.csv').open('x',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    report=dict(at=now(),cases=len(rows),order=digest(root/'order.json'),table=digest(root/'comparisons.csv'),
           numerical_passes=sum(r['numerical_pass'] is True for r in rows),
           discrepancies=sum(r['verdict']=='numerical_failure' for r in rows),
           detected_input_differences=len(rows),as_expected=sum(r['matched_expectation'] for r in rows))
    write(root/'summary.json',report)
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path('runs')/('ambiguity-'+uuid4().hex[:10]))
    a=p.parse_args()
    data=run(a.root)
    print(a.root,data)
    raise SystemExit(int(data['cases']!=data['as_expected']))
