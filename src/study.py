"""Overmind case import, deterministic local workers and evidence-based branching."""
from __future__ import annotations
from pathlib import Path
from uuid import uuid4
import math
import sys
from .dispatch import now, write, read, read_numeric, digest
from .hatchery import Hatchery,canonical
from . import beam, modal, heat, units

LOCAL_KINDS=frozenset(('ritz','wedge_mac','wedge_cross','heat_formula','heat','heat_test','formula','beam','correct',
                       'contrast','inquiry','section_check','limits','spectrum','print_precision'))
REASONS={'compliance':'端点超差，合力与力矩仍一致。先估计等效刚度比，再核输入。',
         'equilibrium':'平衡量超差，查载荷与力臂。','section':'反力和端点一致而截面量超差，核截面与材料。'}


def validate_roles(specs):
    """The generic queue does not ascribe meaning to task names. The beam adapter does."""
    if specs.get('compare',{}).get('kind')!='contrast':
        return
    contracts={
        'reference':('formula',{'protocol'},set()),
        'solve':('beam',{'model'},set()),
        'compare':('contrast',{'protocol'},{'reference','solve'}),
        'inquiry':('inquiry',set(),{'compare'}),
        'inspect':('section_check',{'model','protocol'},{'inquiry'}),
        'rebuild':('correct',{'protocol'},{'inspect'}),
        'recheck':('contrast',{'protocol'},{'reference','rebuild'})}
    for name,item in specs.items():
        if name.lower() not in contracts:
            continue
        expected=contracts.get(name)
        actual=(item['kind'],set(item.get('uses',())),set(item.get('depends',())))
        failed={'compare'} if name=='inquiry' else set()
        if (actual!=expected or any(set(item.get(field,()))!=failed
                                    for field in ('inspect_failed','only_on_failure'))):
            raise ValueError('incompatible beam role: '+name)


def describe(h,task,specs,refs):
    validate_roles(specs)
    if task=='inquiry' and specs.get('compare',{}).get('kind')=='contrast':
        measurement=h.result('compare')
        if measurement['status']!='failed' or not measurement['values']:
            raise ValueError('no physical comparison for inquiry')
        k=classify(measurement['values'])
        if not k:
            raise ValueError('no measurable discrepancy')
        return dict(reason=REASONS[k],branch=k,cost='一次诊断，不重算',evidence=refs,
                    comparison_attempt=measurement['attempt'])


def claim_task(h,task=None,executor='deterministic',seconds=120,*,local_only=False):
    # Queues predating failure_values can be resumed without rewriting old orders.
    # Only a still unclaimed investigation can acquire this extra condition.
    specs=h._specs()
    if (specs.get('compare',{}).get('kind')=='contrast' and 'inquiry' in specs and
            specs['inquiry'].get('failure_form')!='mapping' and
            h._status()['inquiry'] in ('blocked','waiting','ready','skipped')):
        validate_roles(specs)
        h.require_failure_values('inquiry',['compare'],'仅调查有实测值的超差。输入或求解失败另查。',form='mapping')
    return h.claim(task,executor,seconds,kinds=LOCAL_KINDS if local_only else None,describe=describe)


def step(name,kind,objective,uses=(),depends=(),failed=()):
    return dict(id=name,kind=kind,objective=objective,uses=list(uses),depends=list(depends),
                inspect_failed=list(failed))


def create_static(root,case,model,run=None):
    if case['domain']!='benchmark':
        raise ValueError('static check requires benchmark')
    units.validate('beam',case)
    units.validate('beam',model,model=True)
    h=Hatchery.create(root,case['paper'],run or 'r-'+uuid4().hex[:14],case['claim'])
    try:
        h.put('protocol',case)
        h.put('model',model)
        h.plan([step('reference','formula','按冻结输入算独立解析值',['protocol']),
                step('solve','beam','按模型组装并求解静力响应',['model']),
                step('compare','contrast','先检验端点挠度，再查反力、力矩和截面',['protocol'],['reference','solve'])],
                '同一目标的解析路径和离散路径相互隔离，比较等待两者完成。')
        return h
    except BaseException:
        h.close()
        raise


def create_spectrum(root,case,run=None):
    model=units.spectrum(case)
    h=Hatchery.create(root,case['paper'],run or 'r-'+uuid4().hex[:14],case['claim'])
    try:
        h.put('protocol',case)
        h.put('model',model)
        h.plan([step('limits','limits','量纲与无端体极限'),
                step('solve','spectrum','不传递参考值，求正根与扫描复核',['model'],['limits']),
                step('compare','print_precision','逐项检查印刷值的绝对偏差',['protocol'],['solve'])],
                '先验证极限，再用升序双扫描闭式求根。参考值仅传比较工位。')
        return h
    except BaseException:
        h.close()
        raise


def create_heat(root,case,run=None):
    units.validate('heat',case)
    h=Hatchery.create(root,case['paper'],run or 'r-'+uuid4().hex[:14],case['claim'])
    try:
        h.put('protocol',case)
        h.put('model',dict(params=case['params'],n=case['n']))
        h.plan([step('reference','heat_formula','解析热流和温度',['protocol']),
                step('solve','heat','线性单元求稳态温度',['model']),
                step('compare','heat_test','检查节点、热平衡和场误差',['protocol'],['reference','solve'])],
               '复用同一调度器，独立热传导模型。')
        return h
    except BaseException:
        h.close()
        raise


def response(values,method,units,*,failed=False,anomalies=(),assumptions=(),gaps=(),
             hypothesis='独立求解或网格加密可核查',next_action='回收'):
    return dict(status='failed' if failed else 'done',method=method,values=values,units=units,
                anomalies=list(anomalies),assumptions=list(assumptions),gaps=list(gaps),
                hypothesis=hypothesis,next=next_action)


def _values(bundle,key):
    return bundle[key]['delivery']['values']


def _number(value):
    return type(value) in (int,float) and math.isfinite(value)


def _tolerances(protocol):
    for key in ('atol','rtol'):
        v=protocol[key]
        if not _number(v) or v<0:
            raise ValueError('invalid tolerance '+key)


def contrast(bundle):
    case=bundle['protocol']
    units.validate('beam',case)
    _tolerances(case)
    ref=_values(bundle,'reference')
    actual=_values(bundle,'solve' if 'solve' in bundle else 'rebuild')
    for r in (actual,ref):
        units.validate_units('beam',r['units'],outputs=True)
    n=actual['mesh']['n']
    if type(n) is not int or n!=case['n']:
        raise ValueError(f"beam mesh mismatch: expected {case['n']}, received {n}")
    tests={}
    for key in ['tip','force','moment','I']:
        diff=abs(actual[key]-ref[key])
        tol=case['atol']+case['rtol']*abs(ref[key])
        if not math.isfinite(tol):
            raise ValueError('non-finite comparison limit')
        tests[key]=dict(observed=actual[key],reference=ref[key],abs_error=diff,
                        limit=tol,ratio=actual[key]/ref[key],ok=diff<=tol)
    failed=[k for k,v in tests.items() if not v['ok']]
    return response(tests,'按冻结容差逐量比较',ref['units'],failed=bool(failed),anomalies=failed,
                    hypothesis='若只改变刚度，端点响应会变而静定反力不变。',
                    next_action='按偏差决定增援' if failed else '回收')


def classify(measurements):
    bad={k for k,m in measurements.items() if not m['ok']}
    if not bad:
        return None
    if bad & {'force','moment'}:
        return 'equilibrium'
    if 'tip' in bad:
        return 'compliance'
    return 'section'


def diagnose(signals):
    observed=signals['measurements']
    k=classify(observed)
    if not k:
        raise ValueError('no discrepancy')
    r={key:m['ratio'] for key,m in observed.items()}
    if k=='compliance':
        factor=1/r['tip']
        return response(dict(branch=k,inferred_EI_ratio=factor,ratios=r),
           '静定合力和力矩一致时，假定跨度、载荷形状和约束不变，由端点柔度反推 EI 比。',
           'dimensionless',hypothesis='若纯截面原因，独立测得的 I 比应与推得的 EI 比一致。',
           gaps=['仅凭反力与挠度不能区分弹性模量、惯性矩和额外柔度。'],
           next_action='对照原始截面、材料与约束。')
    ratio_L=r['moment']/r['force']
    ratio_q=r['force']/ratio_L
    ratio_EI=ratio_q*ratio_L**4/r['tip']
    return response(dict(branch=k,ratios=r,inferred_L_ratio=ratio_L,inferred_q_ratio=ratio_q,
                         inferred_EI_ratio=ratio_EI),
                    '先以力矩比除以反力比推跨长比，再由合力比推载荷比，由位移比反推刚度。',
                    'dimensionless',assumptions=['全跨均布载荷，小挠度，固支不变。'],
                    hypothesis='核对模型中的跨度、全跨载荷、材料刚度及截面惯性矩。',
                    next_action='核对原始输入。')


def inspect_model(bundle):
    actual=bundle['model']['params']
    target=bundle['protocol']['params']
    diag=_values(bundle,'inquiry')
    changed={k:dict(given=v,observed=actual[k]) for k,v in target.items() if actual[k]!=v}
    inertia_ratio=(actual['b']/target['b'])*(actual['h']/target['h'])**3
    stiffness=inertia_ratio*(actual['E']/target['E'])
    proposed=dict(inferred_EI_ratio=stiffness,inferred_L_ratio=actual['L']/target['L'],
                  inferred_q_ratio=actual['q']/target['q'])
    checks={k:math.isclose(float(diag[k]),v,abs_tol=1e-10,rel_tol=1e-8)
            for k,v in proposed.items() if k in diag}
    agree=bool(checks) and all(checks.values())
    if diag.get('branch')=='section':
        agree=agree and math.isclose(inertia_ratio,diag['ratios']['I'],rel_tol=1e-8)
    ok=bool(changed) and agree
    return response(dict(changes=changed,I_ratio=inertia_ratio,EI_ratio=stiffness,consistent=agree,
                         predictions=checks),
                    '逐项比较独立冻结的目标与模型输入，利用尺寸幂次检验预测。',
                    bundle['protocol']['units'],failed=not ok,
                    anomalies=[] if ok else ['参数差异不能解释实测'],
                    hypothesis='按冻结目标重新建模，应恢复四量一致。',
                    next_action='新建修正尝试' if ok else '保留未决')


def evaluate(kind,inputs):
    if kind in ('formula','contrast','correct','section_check','heat_formula','heat_test'):
        units.validate('heat' if kind.startswith('heat_') else 'beam',inputs['protocol'])
    if kind in ('beam','heat','section_check'):
        units.validate('heat' if kind=='heat' else 'beam',inputs['model'],model=True)
    if kind in ('wedge_mac','wedge_cross'):
        from .mac import solve,against_reference
        from fractions import Fraction as Q
        root=Path(__file__).resolve().parents[1]
        fixed=read(root/'inputs/MAC.json')
        if any(inputs.get(k)!=fixed[k] for k in ('printed','model','metrics')):
            raise ValueError('supported only for the stated wedge benchmark')
        if kind=='wedge_mac':
            vals=solve(inputs['printed'])
            return response(vals,'残差与 Rayleigh 商分判，惯性计数和谱隙夹住连续体模态角。','dimensionless',
                anomalies=['能量等效频率与印刷窗不交'] if vals['omega']['disjoint'] else [],
                hypothesis='盲算连续振型的两种 MAC 应落在谱隙界内。',next_action='取回盲算结果后逐量核验。')
        vals=against_reference(inputs['printed'],_values(inputs,'mode_reference'))
        proof=_values(inputs,'projection')
        roots=proof['eigen']['trials'][-1]['roots']
        matches=[Q(r['lo'])<=Q(u)<=Q(r['hi']) for r,u in zip(roots,vals['omega'],strict=True)]
        for k,v in vals['loss'].items():
            a,b=proof['metrics'][k]['center']['loss']
            matches.append(Q(a)<=Q(v)<=Q(b))
        vals.update(checks=matches)
        return response(vals,'独立连续频率与首振型投影核验。前三项为频率，末两项为质量和能量损失。','dimensionless',
            failed=not all(matches),anomalies=[i for i,v in enumerate(matches) if not v],
            gaps=['物理条件由主会话给定，非独立读文。'])
    if kind=='ritz':
        from .ritz import solve_case
        given,=inputs.values()
        vals=solve_case(given['params'],given['modes'],given['unit'])
        failed=[r['mode'] for r in vals['trials'][-1]['roots'] if not r['certified']]
        return response(vals,'积分 Legendre 基，有限维 Ritz 逼近与尾项界，精确有理数惯性计数',given['unit'],
                        failed=bool(failed),anomalies=failed,assumptions=['保守轴力、无阻尼、Euler–Bernoulli 梁。'])
    if kind=='heat_formula':
        vals=heat.reference(inputs['protocol']['params'])
        return response(vals,'一维稳态热传导解析解',vals['units'])
    if kind=='heat':
        vals=heat.solve(inputs['model']['params'],inputs['model']['n'])
        return response(vals,'热传导有限元，右端对流',vals['units'])
    if kind=='heat_test':
        vals=heat.compare(_values(inputs,'solve'),_values(inputs,'reference'),inputs['protocol'])
        bad=[k for k,v in vals.items() if not v['ok']]
        return response(vals,'七项热量和温度比较',inputs['protocol']['units'],
                        failed=bool(bad),anomalies=bad)
    if kind=='formula':
        vals=beam.reference(inputs['protocol']['params'])
        return response(vals,'独立解析积分与静力平衡',vals['units'])
    if kind in ('beam','correct'):
        model=inputs['model'] if kind=='beam' else inputs['protocol']
        vals=beam.solve(model['params'],model['n'])
        return response(vals,'三次 Hermite 梁，等效节点荷载，固支后带状 LDLᵀ',vals['units'],
                        assumptions=['小挠度、线弹性、等截面、全跨恒载。'])
    if kind=='contrast':
        return contrast(inputs)
    if kind=='inquiry':
        measures=_values(inputs,'compare')
        visible={k:measures[k] for k in ('tip','force','moment')}
        if classify(visible) is None:
            visible['I']=measures['I']
        return diagnose(dict(measurements=visible))
    if kind=='section_check':
        return inspect_model(inputs)
    if kind=='limits':
        return response(modal.preflight(),'无质量极限、非负动能及量纲检查','dimensionless')
    if kind=='spectrum':
        units.spectral_model(inputs['model'])
        vals=[modal.calculate(**r) for r in inputs['model']]
        return response(vals,'精确基函数行列式双步长扫描与二分','sqrt(Omega), dimensionless',
                        gaps=['变号扫描本身不能保证没有漏根，需异构校核。'])
    if kind=='print_precision':
        from .scientific import spectral_assessment
        if inputs['solve']['delivery'].get('units')!=units.FREQUENCY:
            raise ValueError('expected dimensionless spectral output')
        _tolerances(inputs['protocol'])
        vals=modal.compare(_values(inputs,'solve'),inputs['protocol'])
        if not vals:
            raise ValueError('empty comparison')
        bad=[dict(mu=x['mu'],gamma=x['gamma'],delta=x['delta'],mode=x['mode'],error=x['error'],
                  decision=x['decision']) for x in vals if x['ok'] is not True]
        assessment=spectral_assessment(vals, inputs['protocol'])
        gaps=list(assessment['missing'])
        if assessment['facts']['uncertain']:
            gaps.append('夹界与容差边界相交，未决')
        result=response(vals,'按弱式有理惯性夹界比较无量纲有序根与容差窗',units.FREQUENCY,
                        failed=bool(bad),anomalies=bad,gaps=gaps,
                        hypothesis='相容性限所列模型与所选印刷值，差异原因未定。',
                        next_action=assessment['next'])
        result['assessment']=assessment
        return result
    raise ValueError('unknown local executor '+kind)


def record(h,t,result,command,code,extra=(),*,source=None):
    out=h.output_directory(t)
    if (t['paper'],t['claim'])==('P01','origin'):
        from .origin import validate_values
        # Confirm every supplied root before staging, even those not used in the comparison.
        validate_values(t['kind'],list(h.resolve(t).values()),result,rebuild=True)
    raw=out/'raw.json'
    write(raw,result['values'])
    identity={k:t[k] for k in ('paper','run','claim','task','attempt','job','instance')}
    delivery={**identity,**result,'at':now(),'commands':[dict(argv=command,exit_code=code,
              scope='in-process worker return code, not enclosing CLI exit status',invocation=sys.orig_argv)],
              'artifacts':['raw.json',*extra],
              'evidence':dict(inputs=t['inputs'],raw_sha256=digest(raw),
                              source=source if source is not None else
                              {s.name:digest(s) for s in Path(__file__).parent.glob('*.py')})}
    write(out/'delivery.json',delivery)
    return h.submit(t['task'],t['instance'])


def work(h,t):
    inputs=h.resolve(t)
    if t['kind'] not in LOCAL_KINDS:
        raise ValueError('external worker required')
    validate_roles(h._specs())
    out=h.output_directory(t)
    if (out/'delivery.json').exists():
        raise ValueError('staged delivery present: verify the evidence and use submit with the original instance')
    if (out/'raw.json').exists():
        raise ValueError('partial staging: retain it, recover after the worker has exited, then retry')
    code=0
    try:
        result=evaluate(t['kind'],inputs)
        canonical(result)
    except (ArithmeticError,ValueError,TypeError,KeyError) as err:
        code=1
        result=response({},'执行未完成',{},failed=True,anomalies=[type(err).__name__+': '+str(err)],
                        next_action='检查输入或模型')
    return record(h,t,result,[sys.executable,*sys.orig_argv[1:]],code)


def work_ready(h):
    while (t:=claim_task(h,local_only=True)) is not None:
        work(h,t)
    return h.snapshot()['status']


def submit_external(h,task,instance):
    """Check a public operator submission inside the promotion transaction."""
    def confirm(t,delivery,files):
        if t['kind']=='native_review':
            raise ValueError('use src.mission collect for a host task')
        if t['kind'] in LOCAL_KINDS:
            out=h.output_directory(t)
            for path,vals in [('raw.json',delivery['values']),('delivery.json',delivery)]:
                if canonical(read_numeric(out/path))!=canonical(vals):
                    raise ValueError('inconsistent submitted data '+path)
        if 'receipt_check' in t:
            return  # Hatchery enforces the rule regardless of this callback.
        if (t['paper'],t['claim'])==('P01','adaptive'):
            from .adaptive import check,source
            if (delivery['evidence'].get('source')!=source() or
                    read(h.base/'order.json')['source']!=source()):
                raise ValueError('adaptive submission requires the current registered numerical source')
            check(t['kind'],list(h.resolve(t).values()),delivery)
            return
        if (t['paper'],t['claim'])==('P01','origin'):
            from .origin import validate_values
            validate_values(t['kind'],list(h.resolve(t).values()),delivery,rebuild=True)
            return
        if delivery['status']=='failed' and delivery['values']=={}:
            return
        kind=t['kind']
        from . import recheck
        if kind in recheck.SUPPORTED:
            recheck.verify(kind,h.resolve(t),delivery)
        if kind=='print_precision':
            # Legacy rows can be audited, but new submissions require certificates.
            expected=evaluate(kind,h.resolve(t))
            if canonical(expected['values'])!=canonical(delivery['values']):
                raise ValueError('external comparison lacks the current certificate')
            if 'assessment' in delivery and canonical(expected['assessment'])!=canonical(delivery['assessment']):
                raise ValueError('scientific assessment conflicts with certified rows')
    return h.submit(task,instance,validate=confirm)


def react(h):
    state=h.snapshot()
    validate_roles(state['tasks'])
    if state['tasks'].get('compare',{}).get('kind')!='contrast':
        return False
    if state['status'].get('compare')!='failed' or 'inquiry' in state['tasks']:
        return False
    signal=h.result('compare')['values']
    if not signal:
        return False
    branch=classify(signal)
    if not branch:
        return False
    h.plan([dict(step('inquiry','inquiry','根据当前异常项判别平衡、柔度或截面问题。',[],['compare'],['compare']),
                 only_on_failure=['compare'],failure_values=['compare'],failure_form='mapping')],
           REASONS[branch],cost='一次诊断，不重算',evidence=signal,validate=validate_roles)
    return True


def reconcile(h):
    state=h.snapshot()
    validate_roles(state['tasks'])
    if state['status'].get('inquiry')!='done':
        return False
    if 'inspect' not in state['tasks']:
        h.plan([step('inspect','section_check','对照独立预测和参数来源',['model','protocol'],['inquiry'])],
               '已收到首判，揭示原模型以验证预测。',evidence=h.result('inquiry')['values'])
    work_ready(h)
    state=h.snapshot()
    if state['status'].get('inspect')!='done' or 'rebuild' in state['tasks']:
        return False
    h.plan([step('rebuild','correct','另建与目标一致的模型',['protocol'],['inspect']),
            step('recheck','contrast','保留初次失败，比较修正尝试',['protocol'],['reference','rebuild'])],
           '输入差异与物理预测相容。冻结解析参照，另建修正作业。',evidence=h.result('inspect')['values'])
    work_ready(h)
    return True


def seal(h):
    report=h.snapshot()
    report['checks']=h.verify()
    dest='snapshot-'+uuid4().hex[:10]+'.json'
    write(h.base/dest,report)
    return dest
