"""A prospective example of routing finite spectra by physical evidence.

Use a fixed, pre-drawn cohort. Compare with a common independent variational
enclosure per model. A failed comparison can justify a new coordinate choice.
No table values, blind predictions or target verdicts are used at dispatch.
"""
import argparse
from copy import deepcopy
from fractions import Fraction as Q
from pathlib import Path
import sys
import json
from collections import Counter
from uuid import uuid4
from . import late,ritz,band
from .dispatch import digest,read,write,now,identifier
from .hatchery import Hatchery,canonical
from .tabledata import ROOT
from .receipt_checks import ORIGIN
from .study import step,response,record
from .ledger import require
from . import replay_inputs
from .isolation import bounds,distance

PLAN='inputs/CHANGE_origin.json'
SAMPLE='inputs/CHANGE_sample.json'
BLIND='inputs/CHANGE_blind.json'
SPEC='finite_trial'
CERT='rank_enclosure'
COMPARE='assess_trial'
NEW='change_coordinate'
REASONS={
    'upper_limit':'该根的下界超过连续体本阶能量上界。',
    'different':'该根通过初筛，但与连续体夹界的最小距离超过容差。',
    'missing':'本阶正根在指定窗口内缺失。',
    'unresolved':'隔根或误差区间未决。'}
SRC='origin band ritz late taylor isolation ledger study hatchery dispatch receipt_checks replay_inputs'.split()


def case(root):
    require(digest(root/PLAN)=='ba7b94dc51dc55f9f80e29795e76ff4eb87fd772c380088ad4e77b9b65cf3422'
            and digest(root/SAMPLE)=='19c4a68387104605220962ff9abab57cffaf24931338dc48371d2d3c318a9c48',
            'wrong fixed experiment inputs')
    inputs=replay_inputs.load(root,'origin',PLAN)
    protocol=inputs[PLAN]
    sample=inputs[SAMPLE]
    blind=inputs[BLIND]
    require(sample['protocol']==digest(root/PLAN) and sample['inputs']==digest(root/BLIND)
            and sample['at']==blind['at']>protocol['at'],'wrong sample or study order')
    values=sample['values']
    require(len(values)==4 and all(type(v) is int for v in values) and
            all(a<=v<=b for v,(a,b) in zip(sorted(values),[(6050,6999),(7450,7850),(8000,8000),(8500,9599)])),
            'draw outside the protocol')
    models={}
    for key,v in zip('abcd',values):
        model=deepcopy(protocol['model']['params'])
        model['bodyR'][0]=f'{v//10000}.{v%10000:04d}'
        models[key]=model
    require(canonical(models)==canonical(sample['models']) and canonical(blind['models'])==
            canonical({k:m for k,m in models.items() if Q(m['bodyR'][0])!=Q(4,5)}),'changed cohort')
    return protocol,models


def setup(label,parent=None):
    cfg,models=case(ROOT)
    observed={k:cfg[k] for k in ('bits','horizon','mode','epsilon')}
    observed['protocol']=digest(ROOT/PLAN)
    with Hatchery.create(parent or ROOT/'runs','P01',label,cfg['claim']) as h:
        h.put('rule',observed)
        plan=[]
        for p in cfg['orders']:
            h.put(f'degree_{p}',p)
        for key,params in models.items():
            name='params_'+key
            h.put(name,params)
            ref='reference_'+key
            plan.append(step(ref,CERT,'以弱式惯性独立夹住本阶根，并给出能量上界。',[name,'rule']))
            for p in cfg['orders']:
                code=f'{key}_{p}'
                trial='trial_'+code
                plan.append(step(trial,SPEC,'从给定左端展开、记录正根与行列式摘要。',[name,'rule',f'degree_{p}']))
                plan.append(step('compare_'+code,COMPARE,'先核阶次能否成立，再按绝对差与物理参照比较。',
                                 depends=[trial,ref],failed=[trial]))
        for item in plan:
            item['receipt_check']=ORIGIN
        h.plan(plan,cfg['question'],cost='每个输入一次惯性核算，每个幂次一次求根和一次比较。',
               evidence=dict(protocol=digest(ROOT/PLAN),sample=digest(ROOT/SAMPLE),
                             replay=replay_inputs.MANIFESTS['origin']))
        return h.base


def certificate(params,rule):
    rank=rule['mode']
    cap=max(band.bubble(params,rank))
    positive=band.stability(params)
    log=[]
    for n in (28,40,56):
        system=ritz.assemble(params,n)
        root=ritz.certify(system,rank)
        log.append(root)
        if root['certified']:
            break
    return dict(params=params,rule=rule,trials=log,stability=positive,z_ceiling=str(cap),
           enclosure=[root['lo'],root['hi']] if root['certified'] else None)


def calculate(params,rule,p,reverse):
    require(rule['horizon']==late.HORIZON,'solver expects the fixed horizon')
    require(rule['bits']>=late.BITS,'insufficient requested precision')
    # late.evaluate fixes its grid at 48 bits. Build the requested grid directly.
    from .isolation import isolate
    from .taylor import Expansion
    from hashlib import sha256
    local,h=late.local_model(params,reverse)
    engine=Expansion(local)
    degree,poly,_=next(engine.determinants(engine.columns(p),start=p))
    transformed=tuple(a/h**(2*i) for i,a in enumerate(poly))
    code=sha256(','.join(map(str,transformed)).encode('ascii')).hexdigest()
    why=None
    try:
        pairs=isolate(transformed,rule['mode'],bits=rule['bits'],horizon=rule['horizon'])
        if any(a[1]>=b[0] for a,b in zip(pairs,pairs[1:])):
            raise ArithmeticError('overlapping isolated roots')
    except ArithmeticError as exc:
        pairs=[]
        why=str(exc)
    return dict(params=params,rule=rule,degree=degree,reverse=reverse,local=local,frequency_ratio=str(h),
                polynomial=code,z=[[str(a),str(b)] for a,b in pairs],unresolved=why)


def compare(trial,certificate):
    require(canonical(trial['params'])==canonical(certificate['params']) and
            trial['rule']==certificate['rule'] and certificate['enclosure'],'incompatible physical reference')
    rule=trial['rule']
    ref=tuple(map(Q,certificate['enclosure']))
    result=dict(trial=trial,reference=certificate,diagnosis=None,interval=None,distance=None)
    if trial['unresolved']:
        return dict(result,diagnosis='unresolved')
    if len(trial['z'])<rule['mode']:
        return dict(result,diagnosis='missing')
    pair=tuple(map(Q,trial['z'][rule['mode']-1]))
    observed=bounds(pair,'lambda')
    delta=distance(observed,ref)
    result.update(interval=list(map(str,observed)),distance=list(map(str,delta)))
    if pair[0]>Q(certificate['z_ceiling']):
        result['diagnosis']='upper_limit'
    elif delta[0]>Q(rule['epsilon']):
        result['diagnosis']='different'
    elif delta[1]>Q(rule['epsilon']):
        result['diagnosis']='unresolved'
    return result


def versions():
    return {n+'.py':digest(ROOT/'src'/(n+'.py')) for n in SRC}


def submit(h,t,data,label,why=None):
    delivery=response(data,label,'λ=√Ω，z=λ⁴，无量纲',failed=bool(why),anomalies=[why] if why else [],
           assumptions=['给定模型，按左截面单位和同一质量定义解释。'],
           gaps=['本案比较有限展开与连续梁，不能识别原作者的停机实现。'],
           hypothesis='反向展开若改变收敛速度，应当可以在相同幂次按同一判据复核。',
           next_action='若首次比较失配，仅为该项追加变换坐标的工单。' if t['kind']==COMPARE and why else '保留证据')
    record(h,t,delivery,[sys.executable,*sys.orig_argv[1:]],int(bool(why)),
           source=versions())
    print(t['task'],delivery['status'],why or '',flush=True)


def initial(h):
    while t:=h.claim(executor='deterministic',seconds=180,kinds={SPEC,CERT,COMPARE}):
        items=list(h.resolve(t).values())
        require(t['kind']==COMPARE or items[1]['protocol']==digest(ROOT/PLAN),'wrong protocol')
        if t['kind']==SPEC:
            data=calculate(*items,False)
            submit(h,t,data,'有理级数按幂截断，从左端展开。',data['unresolved'])
        elif t['kind']==CERT:
            data=certificate(*items)
            submit(h,t,data,'一次求取弱式根界与分片试函数上界。',None if data['enclosure'] else 'unproved')
        else:
            data=compare(*(x['delivery']['values'] for x in items))
            submit(h,t,data,'连续模型上界与独立区间绝对误差。',data['diagnosis'])


def active_failure(h,key):
    prior=h._load_attempt(key)
    require(prior is not None and prior['status']=='failed','comparison no longer failed')
    values=h.result(key)['values']
    why=values['diagnosis']
    require(why in REASONS and compare(values['trial'],values['reference'])==values,'unverified observation')
    return dict(task=key,attempt=prior['seq'],sha256=prior['digest'],cause=why)


def schedule(h):
    state=h.snapshot()
    for key,spec in state['tasks'].items():
        if spec['kind']!=COMPARE or state['status'][key]!='failed':
            continue
        name='reverse_'+key
        if name in state['tasks']:
            continue
        cited=active_failure(h,key)
        job=step(name,NEW,'换到另一端重建同一阶次，并在原单位复验。',depends=[key],failed=[key])
        job.update(only_on_failure=[key],observed_field='diagnosis',receipt_check=ORIGIN)
        def guard(_):
            require(active_failure(h,key)==cited,'prior finding changed')
        h.plan([job],REASONS[cited['cause']]+' 用同一物理模型和容差检验展开方向。',
               cost='只重算该模型的一个幂次，沿用原物理夹界。',evidence=cited,validate=guard)


def explain(h,key,specs,refs):
    parent,=specs[key]['depends']
    evidence=active_failure(h,parent)
    return dict(basis='observed_failure',reason=REASONS[evidence['cause']]+' 保持幂次与误差限，改从右端展开。',
                cost='一次根隔离与原界比较。',evidence=refs,field='diagnosis',observation=evidence['cause'])


def correct(h):
    while t:=h.claim(executor='deterministic',seconds=180,kinds={NEW},describe=explain):
        parent,=h.resolve(t).values()
        old=parent['delivery']['values']
        source=old['trial']
        require(not source['reverse'],'second change of direction')
        new=calculate(source['params'],source['rule'],source['degree'],True)
        outcome=compare(new,old['reference'])
        submit(h,t,outcome,'反向展开，按原左端单位换回 z 后隔根。',outcome['diagnosis'])


def validate_values(kind,items,delivery,*,rebuild=False):
    """Bind local receipts to the current inputs. Re-solve on untrusted CLI import."""
    value=delivery['values']
    require(isinstance(value,dict) and value and delivery['units']=='λ=√Ω，z=λ⁴，无量纲',
            'missing or wrong numerical data')
    if kind in (CERT,SPEC):
        params,rule,*degree=items
        require(canonical(value['params'])==canonical(params) and canonical(value['rule'])==canonical(rule),
                'model or rule differs from ticket')
        if kind==SPEC:
            p,=degree
            require(value['degree']==p and value['reverse'] is False,'wrong forward order or orientation')
            why=value['unresolved']
            if rebuild:
                require(canonical(calculate(params,rule,p,False))==canonical(value),'incorrect forward root')
        else:
            require(not degree and value['trials'][-1]['mode']==rule['mode'],'wrong reference mode')
            term=value['trials'][-1]
            expected=[term['lo'],term['hi']] if term['certified'] else None
            require(value['enclosure']==expected,'reference interval differs from certificate')
            why=None if expected else 'unproved'
            if rebuild:
                require(canonical(certificate(params,rule))==canonical(value),'incorrect reference calculation')
    elif kind in (COMPARE,NEW):
        if kind==COMPARE:
            trial,ref=(i['delivery']['values'] for i in items)
        else:
            cause,=items
            old=cause['delivery']['values']
            prior=old['trial']
            ref=old['reference']
            trial=value['trial']
            require(cause['delivery']['status']=='failed' and old['diagnosis'] in REASONS
                    and not prior['reverse'] and trial['reverse'] is True and all(
                    canonical(prior[k])==canonical(trial[k]) for k in ('degree','params','rule')),
                    'wrong predecessor or change of direction')
            if rebuild:
                require(canonical(calculate(prior['params'],prior['rule'],prior['degree'],True))==
                        canonical(trial),'incorrect reverse root')
        expected=compare(trial,ref)
        require(canonical(value)==canonical(expected),'comparison does not match the assigned reference')
        why=expected['diagnosis']
    else:
        raise ValueError('unknown coordinate experiment task')
    require(delivery['status']==('failed' if why else 'done') and
            delivery['anomalies']==([why] if why else []),'inconsistent disposition')


def audit_receipts(state,load,*,rebuild=False,history=False):
    """Never promote an obsolete measurement merely because it exists on disk."""
    for a in state['attempts']:
        if not a['artifact'] or (a['obsolete'] and not history):
            continue
        ticket=load(a['ticket'])
        inputs=[load(i['path']) for i in ticket['inputs']]
        try:
            validate_values(ticket['kind'],inputs,load(a['artifact'])['delivery'],rebuild=rebuild)
        except (ValueError,KeyError,TypeError,IndexError,ArithmeticError) as exc:
            raise ValueError(f"{a['task']} attempt {a['seq']} ({a['artifact']}): {exc}") from exc


def verify_routes(state,*,current=False):
    """A task name alone never establishes coverage. Check the whole measured graph.

    Older signed records lack mandatory intake markers. They may be inspected
    together, but never issued to the new workers as a continuation.
    """
    tasks=state['tasks']
    inputs=state['inputs']
    degrees=sorted(k for k in inputs if k.startswith('degree_'))
    models=sorted(k for k in inputs if k.startswith('params_'))
    require(models and degrees and set(inputs)=={'rule',*models,*degrees},'incomplete origin inputs')
    rules={s.get('receipt_check') for s in tasks.values()}
    require(rules=={ORIGIN} or (not current and rules=={None}),
            'missing directional acceptance rule, audit legacy queues without resuming')
    expected=set()
    def link(key,kind,uses=(),deps=(),failed=(),guard=()):
        job=tasks.get(key)
        require(job and job['id']==key and job['kind']==kind and job['uses']==list(uses)
                and job['depends']==list(deps) and job['inspect_failed']==list(failed)
                and job.get('only_on_failure',[])==list(guard)
                and job.get('observed_field')==('diagnosis' if guard else None),
                'incorrect origin task or cause '+key)
        expected.add(key)
    for model in models:
        key=model.removeprefix('params_')
        ref='reference_'+key
        link(ref,CERT,[model,'rule'])
        for degree in degrees:
            code=key+'_'+degree.removeprefix('degree_')
            trial='trial_'+code
            check='compare_'+code
            link(trial,SPEC,[model,'rule',degree])
            link(check,COMPARE,deps=[trial,ref],failed=[trial])
            if 'reverse_'+check in tasks:
                link('reverse_'+check,NEW,deps=[check],failed=[check],guard=[check])
    require(expected==set(tasks),'unassigned directional work')


def verify_current(state,load):
    verify_routes(state,current=True)
    cfg,sample=case(ROOT)
    controls={k:cfg[k] for k in ('bits','horizon','mode','epsilon')}
    controls['protocol']=digest(ROOT/PLAN)
    values={'rule':controls,**{'degree_'+str(n):n for n in cfg['orders']}}
    supplied=state['inputs']
    require(set(supplied)==set(values)|{'params_'+k for k in sample},'wrong directional cohort')
    require(all(canonical(load(supplied[k]['path']))==canonical(v) for k,v in values.items()),
            'changed directional protocol or degree')
    version=versions()
    for a in state['attempts']:
        if a['artifact'] and not a['obsolete']:
            require(load(a['artifact'])['delivery']['evidence'].get('source')==version,
                    'directional solver changed, create a fresh run')


def outcome(state,stage):
    """A completed measurement may fail. A live lease is never a completed measurement."""
    require(stage in ('initial','schedule','all'),'unknown stage')
    verify_routes(state)
    work=state['tasks']
    statuses=state['status']
    require(work and work.keys()==statuses.keys(),'missing work list')
    pending={}
    unresolved=[]
    for key,spec in work.items():
        status=statuses[key]
        if spec['kind']==NEW:
            parent,=spec['depends']
            require(work[parent]['kind']==COMPARE,'unexpected parent')
            if status=='skipped':
                require(statuses[parent]=='done','missing reason for skipping alternate direction')
            elif status=='failed':
                unresolved.append(key)
            elif status!='done' and (stage=='all' or status!='ready'):
                pending[key]=status
        elif spec['kind']==COMPARE and status=='failed':
            if stage!='initial' and 'reverse_'+key not in work:
                pending[key]='follow-up absent'
        elif status!='done':
            pending[key]=status
    return dict(stage=stage,counts=dict(Counter(statuses.values())),pending=pending,unresolved=unresolved,
                exit_code=3 if pending else 1 if unresolved else 0)


def run(h,stage):
    require(h.meta['claim']=='origin' and h.meta['paper']=='P01' and not h.verify(),'invalid origin queue')
    before=h.snapshot()
    load=lambda rel:read(h.base/rel)
    verify_current(before,load)
    audit_receipts(before,load)
    initial(h)
    if stage!='initial':
        schedule(h)
    if stage=='all':
        correct(h)
    state=h.snapshot()
    require(not h.verify(state),'inconsistent queue after coordinate experiment')
    verify_current(state,load)
    require(before['inputs']==state['inputs'],'directional inputs changed during calculation')
    audit_receipts(state,load)
    return outcome(state,stage)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    group=ap.add_mutually_exclusive_group()
    group.add_argument('--run',type=identifier)
    group.add_argument('--resume',type=Path)
    group.add_argument('--audit',type=Path,help='read-only numerical check of every receipt, including superseded attempts')
    ap.add_argument('--stage',choices=['initial','schedule','all'],default='all')
    args=ap.parse_args()
    if args.audit:
        base=args.audit.resolve(strict=True)
        with Hatchery(base) as h:
            state=h.snapshot()
            require(h.meta['claim']=='origin' and h.meta['paper']=='P01' and not h.verify(state),'invalid study')
            audit_receipts(state,lambda r:read(h.base/r),rebuild=True,history=True)
            print(json.dumps(dict(attempts=len(state['attempts']),
                    verified=sum(bool(a['artifact']) for a in state['attempts']),
                    missing=sum(not a['artifact'] for a in state['attempts']),
                    current=outcome(state,'all')),ensure_ascii=False))
        raise SystemExit(0)
    base=args.resume or setup(args.run or 'origin-'+uuid4().hex[:10])
    print(base,flush=True)
    with Hatchery(base) as h:
        summary=run(h,args.stage)
        print(json.dumps(summary,ensure_ascii=False))
        raise SystemExit(summary['exit_code'])
