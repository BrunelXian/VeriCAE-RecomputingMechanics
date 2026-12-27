"""An end-to-end one-paper experiment, starting from model parameters alone.

Left endpoint tasks look for physically certified Omega intervals. A receipt
listing uncovered ranks is required to commission a right endpoint worker.
Original frequency tables are never read. An audit is a separate operation.
"""
from collections import Counter
from fractions import Fraction as Q
from hashlib import sha256
import argparse
from pathlib import Path
import sys
from uuid import uuid4
from .dispatch import digest,read,now,write,identifier
from . import band,guard,ritz
from .isolation import bounds,distance,isolate
from .hatchery import Hatchery,canonical
from .study import step,record,response
from .ledger import require
from .tabledata import ROOT
from .receipt_checks import ADAPTIVE

PLAN='inputs/CHANGE_auto.json'
SRC='adaptive guard band ritz late taylor isolation study hatchery dispatch ledger receipt_checks replay_inputs'.split()
INITIAL='search_from_left'
RETRY='search_from_right'


def source():
    return {k+'.py':digest(ROOT/'src'/(k+'.py')) for k in SRC+['adaptive_check','screen']}


# Identify the two published *inputs* even when they are jointly replaced.
# These digests contain no targets or frequencies. They assume trusted code.
PROTOCOL_SHA='36d17af7c23032c3132b48f5fc964ea00993f15c9bd05dbc43690dafd5b98702'
MODELS_SHA='c1c79c1003e820d813f13562fe5f06a1a3f86c0f6046a32213443f62fc121f7a'


def fixed_inputs(body):
    from .dispatch import parse_numeric
    def get(path,expected):
        data=body(path)
        require(sha256(data).hexdigest()==expected,'frozen protocol or physical model file changed: '+path)
        return parse_numeric(data.decode('utf-8-sig'))
    cfg=get(PLAN,PROTOCOL_SHA)
    require(cfg['sources'][band.MODELS]==MODELS_SHA,'changed model list')
    return cfg,get(band.MODELS,MODELS_SHA)['models']


def parameters():
    cfg,design=fixed_inputs(lambda p:(ROOT/p).read_bytes())
    case={k.split('/')[1]:v for k,v in design.items() if k.startswith('orders01/')}
    rule={k:cfg[k] for k in ('orders','bits','horizon','unit','epsilon','levels')}
    return case,rule


def setup(label,parent=None):
    cases,rule=parameters()
    with Hatchery.create(parent or ROOT/'runs','P01',label,'adaptive') as h:
        require(cases,'empty model set')
        specs=[]
        h.put('method',rule)
        for name,model in sorted(cases.items()):
            h.put('model_'+name,model)
            specs.append(step(name,INITIAL,'从原左端展开，逐阶检查步间差和物理误差窗。',['model_'+name,'method']))
        for spec in specs:
            spec['receipt_check']=ADAPTIVE
        hashes=dict(protocol=PROTOCOL_SHA,models=MODELS_SHA)
        h.plan(specs,'只交付已通过连续体计数检验的根。无参考值，保留未交付阶次。',evidence=hashes,
               cost='每种物理模型一次，最高幂受协议限制。')
        write(h.base/'order.json',dict(**hashes,at=now(),source=source(),tasks=len(specs),
              argv=[sys.executable,*sys.orig_argv[1:]]))
        return h.base


def solve(model,rule,targets,reverse):
    require(rule['unit']=='Omega' and rule['orders'][0]==3 and
            3<=rule['orders'][1]<=300 and 0<rule['bits']<=160 and 0<rule['horizon']<=64,
            'unsupported observation')
    require(targets and sorted(set(targets))==targets and 1<=min(targets)<=max(targets)<=model['modes'],
            'invalid ranks')
    eps=Q(rule['epsilon'])
    params=model['params']
    stability=band.stability(params)
    cache={}
    def get(n):
        if n not in cache:
            cache[n]=ritz.assemble(params,n)
        return cache[n]
    rows=[]
    selected={}
    previous={}
    tests=[]
    missing=list(targets)
    for p,det in guard.series(params,rule['orders'][1],reverse):
        tag=sha256(','.join(map(str,det)).encode('ascii')).hexdigest()
        note=None
        try:
            pairs=isolate(det,max(missing),bits=rule['bits'],horizon=rule['horizon'])
            if any(a[1]>=b[0] for a,b in zip(pairs,pairs[1:])):
                raise ArithmeticError('rank not isolated')
        except ArithmeticError as exc:
            pairs=[]
            note=str(exc)
        rows.append([p,tag,[[str(a),str(b)] for a,b in pairs],note])
        for k in list(missing):
            observation=bounds(pairs[k-1],'Omega') if k<=len(pairs) else None
            prev=previous.get(k)
            previous[k]=observation
            if not observation or not prev:
                continue
            shift=distance(observation,prev)
            if shift[1]>eps:
                continue
            label,proof=guard.certify(observation,eps,k,rule['levels'],get)
            result=dict(p=p,rank=k,omega=list(map(str,observation)),step=list(map(str,shift)))
            tests.append(dict(**result,status=label,proof=proof))
            if label=='pass':
                selected[str(k)]=result
                missing.remove(k)
        if not missing:
            break
    return dict(model=model,rule=rule,targets=targets,reverse=reverse,stability=stability,records=rows,
                tests=tests,chosen=selected,missing=missing,last=rows[-1][0])


def assignment(kind,items):
    if kind==INITIAL:
        model,rule=items
        return model,rule,list(range(1,model['modes']+1)),False
    require(kind==RETRY,'wrong adaptive worker')
    parent,=items
    results=parent['delivery']['values']
    require(parent['delivery']['status']=='failed' and not results['reverse'] and
            results['missing'],'no measured gaps')
    return results['model'],results['rule'],results['missing'],True


def check(kind,items,delivery):
    """Check a manually submitted result against the exact active problem."""
    truth=solve(*assignment(kind,items))
    require(canonical(delivery['values'])==canonical(truth) and
            delivery['status']==('failed' if truth['missing'] else 'done') and
            delivery['units']=='Ω，无量纲','not the assigned adaptive solution')


def schedule(h):
    snap=h.snapshot()
    added=0
    for name,spec in snap['tasks'].items():
        if spec['kind']!=INITIAL or snap['status'][name]!='failed' or 'right_'+name in snap['tasks']:
            continue
        a=h._load_attempt(name)
        missing=h.result(name)['values']['missing']
        require(missing,'no uncovered mode')
        evidence=dict(task=name,attempt=a['seq'],sha256=a['digest'],cause=missing)
        new=step('right_'+name,RETRY,'保留原结果，仅从另一端追加未通过的阶次。',depends=[name],failed=[name])
        new.update(only_on_failure=[name],observed_field='missing',receipt_check=ADAPTIVE)
        h.plan([new],f'左端预算内未交付 {missing} 阶。改变展开原点后以相同误差要求检验。',
               cost='仅未交付阶次，一次反向展开。',evidence=evidence)
        added+=1
    return added


def describe(h,key,specs,refs):
    parent,=specs[key]['depends']
    missing=h.result(parent)['values']['missing']
    return dict(basis='observed_failure',reason=f'当前缺失 {missing} 阶，换端后以原始左端标度比较。',
                evidence=refs,field='missing',observation=missing,cost='一次反向展开，保持幂次上限。')


def batch(h,kind,remaining):
    versions=source()
    number=0
    while number<remaining:
        t=h.claim(executor='deterministic',seconds=120,kinds={kind},describe=describe if kind==RETRY else None)
        if t is None:
            break
        args=assignment(t['kind'],list(h.resolve(t).values()))
        data=solve(*args)
        unfinished=data['missing']
        result=response(data,'逐幂有理隔根，步间候选按连续梁惯性界逐个复核。','Ω，无量纲',
             failed=bool(unfinished),anomalies=['未交付阶次 '+str(unfinished)] if unfinished else [],
             assumptions=['输入按左端 EI 与线密度单位解释。仅考查指定范围的正根。'],
             gaps=['方法经事后设计，未识别作者程序。'],
             hypothesis='变换展开方向可能使有限预算内通过的阶次改变。',
             next_action='按未交付清单改从另一端展开。' if unfinished and kind==INITIAL else '回收并保留证据。')
        record(h,t,result,[sys.executable,*sys.orig_argv[1:]],int(bool(unfinished)),source=versions)
        number+=1
        if number%10==0 or unfinished:
            print(now(),kind,number,t['task'],data['last'],unfinished,flush=True)
    return number


def verify_scope(state,load,*,revised=False,expected_source=None):
    """Identify any departure from the fixed cohort, including a reduced target list."""
    cases,rule=parameters()
    inputs=state['inputs']
    tasks=state['tasks']
    data=lambda key:load(inputs[key]['path'])
    require(inputs.keys()=={'method',*('model_'+k for k in cases)} and canonical(data('method'))==canonical(rule),
            'input collection or numerical protocol differs')
    changes=[]
    for key,model in cases.items():
        task=tasks[key]
        require(task['kind']==INITIAL and task['uses']==['model_'+key,'method'] and
                not task['depends'] and not task['inspect_failed'],'changed initial assignment '+key)
        supplied=data('model_'+key)
        if canonical(supplied)!=canonical(model):
            require(revised,'changed model '+key+'; use --revised to run it as a separate sensitivity study')
            require(supplied.keys()==model.keys() and
                    all(supplied[x]==model[x] for x in model if x not in ('params','modes')) and
                    type(supplied['modes']) is int and 1<=supplied['modes']<=model['modes'] and
                    supplied['params'].keys()==model['params'].keys(),'unsupported variant '+key)
            band.stability(supplied['params'])
            changes.append(key)
    for key in tasks.keys()-cases.keys():
        spec=tasks[key]
        parent=key.removeprefix('right_')
        require(key.startswith('right_') and parent in cases and spec['kind']==RETRY and
                spec['depends']==spec['only_on_failure']==spec['inspect_failed']==[parent] and
                spec.get('observed_field')=='missing' and not spec['uses'],'unrelated or unguarded follow-up '+key)
    for a in state['attempts']:
        if a['obsolete'] or not a['artifact']:
            continue
        key=a['task']
        model=data('model_'+key.removeprefix('right_'))
        delivery=load(a['artifact'])['delivery']
        result=delivery['values']
        require(isinstance(result,dict) and result and delivery['units']=='Ω，无量纲',
                'empty or incompatible receipt '+key)
        if expected_source is not None:
            require(delivery['evidence'].get('source')==expected_source,'missing or different numerical source '+key)
        reverse=tasks[key]['kind']==RETRY
        if reverse:
            ticket=load(a['ticket'])
            cause=load(ticket['inputs'][0]['path'])['delivery']
            expected=cause['values']['missing']
            require(expected and not cause['values']['reverse'],'unexpected retry '+key)
            require(cause['status']=='failed' and ticket['decision']['observation']==expected,
                    'missing failure evidence '+key)
        else:
            expected=list(range(1,model['modes']+1))
        from .adaptive_check import check_values
        check_values(result,model,rule,expected,reverse)
        require(delivery['status']==('failed' if result['missing'] else 'done'),'wrong disposition '+key)
    return changes


def run(base,stage,maximum,revised=False):
    with Hatchery(base) as h:
        order=read(h.base/'order.json')
        require(order['tasks']==len(parameters()[0]),'incorrect initial model count')
        require(h.meta['claim']=='adaptive' and h.meta['paper']=='P01' and
                order['protocol']==digest(ROOT/PLAN) and order['models']==digest(ROOT/band.MODELS)
                and order['source']==source() and not h.verify(),'invalid or incompatible queue')
        start=now()
        before=h.snapshot()
        load=lambda p:read(h.base/p)
        changes=verify_scope(before,load,revised=revised,expected_source=order['source'])
        require(all(task.get('receipt_check')==ADAPTIVE for task in before['tasks'].values()),
                'missing adaptive acceptance rule')
        if changes:
            print('REVISED MODEL STUDY',changes,flush=True)
        first=batch(h,INITIAL,maximum)
        added=schedule(h) if stage!='first' else 0
        second=batch(h,RETRY,maximum-first) if stage=='all' and first<maximum else 0
        final=h.snapshot()
        require(not h.verify(final),'ledger changed')
        require(order['source']==source() and verify_scope(final,load,revised=revised,
                expected_source=order['source'])==changes and final['inputs']==before['inputs'],
                'parameters changed while running the study')
        open_tasks={k:v for k,v in final['status'].items() if v not in ('done','failed','skipped')}
        unresolved=[]
        for task,spec in final['tasks'].items():
            if spec['kind']==INITIAL and final['status'][task]=='failed':
                if final['status'].get('right_'+task)!='done':
                    unresolved.append(task)
        code=3 if open_tasks or stage!='all' else 1 if unresolved else 0
        report=dict(start=start,end=now(),argv=[sys.executable,*sys.orig_argv[1:]],stage=stage,
                    changed_models=changes,scope='sensitivity' if changes else 'original',
                    entered=len(before['attempts']),new_forward=first,added=added,new_reverse=second,
                    tasks=len(final['tasks']),attempts=len(final['attempts']),events=len(final['events']),
                    status=dict(Counter(final['status'].values())),uncovered=unresolved,pending=open_tasks,exit_code=code)
        write(h.base/('session-'+uuid4().hex[:12]+'.json'),report)
        print(base,code,first,added,second,report['status'],flush=True)
        return code


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group()
    g.add_argument('--run',type=identifier)
    g.add_argument('--resume',type=Path)
    p.add_argument('--stage',choices=['first','schedule','all'],default='all')
    p.add_argument('--maximum',type=int,default=10000)
    p.add_argument('--revised',action='store_true',help='label parameter/rank changes as sensitivity only')
    a=p.parse_args()
    if a.maximum<1:
        p.error('positive maximum required')
    raise SystemExit(run(a.resume or setup(a.run or 'adaptive-'+uuid4().hex[:10]),a.stage,a.maximum,a.revised))
