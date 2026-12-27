"""Fixed unit contracts for the benchmarks and the dimensionless beam spectrum."""
import math

FREQUENCY='sqrt(Omega), dimensionless'
SPECTRUM_COORDINATES=('sqrt(Omega)','λ=√Ω',
    '自由横振全局特征值 λ=√Ω，正值，无量纲，模态升序。无外驱、无时刻和测点。',
    '与 C1 相同的均匀悬臂自由横振 λ=√Ω，正值，无量纲，升序，无时刻和测点，无轴力或地基。')
SPECTRUM_FIELDS={'paper','claim','run','version','frozen','source','statement','observable','units','reference',
                 'error','atol','rtol','justification','checks','blinding','rows'}
RATIOS={'mu','gamma','delta'}


def finite(x):
    return (type(x)==int and abs(x)<10**308) or (type(x)==float and math.isfinite(x))


def ratios(d):
    if not isinstance(d,dict) or set(d)!=RATIOS or any(not finite(v) or not 0<=v<=100 for v in d.values()):
        raise ValueError('spectrum requires only dimensionless mu, gamma, delta in [0,100]')


def spectral_model(rows):
    if not isinstance(rows,list) or not rows:
        raise ValueError('empty spectrum model')
    for r in rows:
        if (not isinstance(r,dict) or set(r)!={'params','modes'} or
                type(r['modes'])!=int or not 1<=r['modes']<=10):
            raise ValueError('expected dimensionless ratios and a mode count in [1,10]')
        ratios(r['params'])


def spectrum(data):
    """Accept the two frozen, pre-contract protocols or an explicit dimensionless convention."""
    if not isinstance(data,dict) or data.keys()-SPECTRUM_FIELDS:
        raise ValueError('unknown spectrum fields or unsupported physical model')
    if 'units' in data:
        u=data['units']
        if (not isinstance(u,dict) or set(u)!=RATIOS|{'target'} or
                any(v not in ('1','dimensionless') for v in u.values())):
            raise ValueError('spectrum units must declare mu,gamma,delta,target dimensionless')
    if data.get('observable','sqrt(Omega)') not in SPECTRUM_COORDINATES:
        raise ValueError('spectrum only compares dimensionless sqrt(Omega)')
    # Legacy numerical rows use the adapter's native convention. Free text
    # cannot supply a missing coordinate, even if the number looks familiar.
    descriptive=set(data)-{'paper','run','claim','rows','atol','rtol'}
    if 'observable' not in data and descriptive:
        raise ValueError('a descriptive spectrum requires an explicit observable, use sqrt(Omega)')
    if ('units' not in data and data.get('observable') not in SPECTRUM_COORDINATES[2:]
            and descriptive):
        raise ValueError('declare spectrum units for a new descriptive protocol')
    if data.get('error','abs(λ_calc−λ_table)')!='abs(λ_calc−λ_table)':
        raise ValueError('unsupported spectrum error convention')
    for k in ('atol','rtol'):
        if not finite(data.get(k)) or data[k]<0:
            raise ValueError('invalid spectrum tolerance '+k)
    if not isinstance(data.get('rows'),list) or not data['rows']:
        raise ValueError('a spectrum requires at least one case')
    model=[]
    for r in data['rows']:
        if (not isinstance(r,dict) or set(r)-RATIOS-{'n','target','extension'} or
                not RATIOS.issubset(r) or type(r.get('extension',False))!=bool or
                type(r.get('n'))!=int or r['n']<1 or not isinstance(r.get('target'),list) or
                not 1<=len(r['target'])<=10 or any(not finite(v) or v<=0 for v in r['target'])):
            raise ValueError('invalid spectrum row or mode count')
        if any(x>=y for x,y in zip(r['target'],r['target'][1:])):
            raise ValueError('spectrum targets must increase')
        for x in r['target']:
            try:
                ok=finite(data['atol']+data['rtol']*x)
            except OverflowError:
                ok=False
            if not ok:
                raise ValueError('non-finite spectrum tolerance')
        pars={k:r[k] for k in ('mu','gamma','delta')}
        ratios(pars)
        model.append(dict(params=pars,modes=len(r['target'])))
    return model


def is_spectrum(specs):
    return tuple(specs.get(k,{}).get('kind') for k in ('limits','solve','compare'))==(
            'limits','spectrum','print_precision')


def spectrum_audit(h,state):
    try:
        def data(k):
            rec=state['inputs'][k]
            return h._verify(rec['path'],rec['sha256'])
        params=spectrum(data('protocol'))
        solver=data('model')
        spectral_model(solver)
        if solver!=params:
            raise ValueError('model ratios or counts differ from spectral protocol')
        if state['status']['solve']=='done':
            from .modal import compare
            record=h.result('solve')
            if record.get('units')!=FREQUENCY:
                raise ValueError('invalid spectrum output label')
            rows=compare(record['values'],data('protocol'))
            if state['status']['compare'] in ('done','failed'):
                verify_spectrum_comparison(rows,h.result('compare'))
    except (ValueError,KeyError,OSError,TypeError,ArithmeticError) as e:
        return [str(e)]
    return []


def verify_spectrum_comparison(expected,delivery):
    """Reconcile current solver output with an internal or external comparison."""
    from .hatchery import canonical
    actual=delivery['values']
    if actual=={} and delivery['status']=='failed':
        return
    if delivery.get('units')!=FREQUENCY or not isinstance(actual,list) or len(actual)!=len(expected):
        raise ValueError('incompatible spectrum comparison format')
    if (delivery['status']=='done')!=all(x['ok'] is True for x in expected):
        raise ValueError('comparison status contradicts the verified frequency windows')
    for reported,computed in zip(actual,expected):
        if not isinstance(reported,dict):
            raise ValueError('expected spectrum comparison object')
        if 'certificate' in reported:
            if canonical(reported)!=canonical(computed):
                raise ValueError('spectrum certificate or row disagrees with recomputation')
        else:
            # Fixed early studies reported the double scan before rational certification.
            old={k:computed[k] for k in ('mu','gamma','delta','n','mode','reference','extension','ok')}
            old.update(observed=computed['original_scan'],error=abs(computed['original_scan']-computed['reference']))
            if canonical(old)!=canonical(reported):
                raise ValueError('legacy spectrum row contradicts current evidence')
BEAM=dict(L='mm',b='mm',h='mm',E='N/mm²',q='N/mm',I='mm⁴',tip='mm',force='N',moment='N·mm')
HEAT=dict(L='m',k='W/(m·K)',h='W/(m²·K)',q='W/m³',T_left='K',T_inf='K',T_right='K',
          flux_left='W/m²',flux_right='W/m²',balance='W/m²',max_free_residual='W/m²',
          max_node_error='K',max_mid_error='K')
CONTRACTS={'beam':(BEAM,{'L','b','h','q','E'}),'heat':(HEAT,{'L','k','h','q','T_left','T_inf'})}
CONSTRAINTS={
    'beam':'静力，左端转角及挠度为零，右自由。小挠度 Euler–Bernoulli 梁，沿高弯曲，全长均布，比较幅值。',
    'heat':'一维等截面、侧面绝热、稳态、均匀材料和常体热源。x 向右，−kT″=q，T(0)=T_left，−kT′(L)=h[T(L)−T_inf]。两端热流密度各自向外为正，按单位面积核算。'}
FIELDS={'paper','claim','run','domain','version','frozen','source','params','units','constraints',
        'reference','n','atol','rtol','error','justification'}


def spelling(value):
    if not isinstance(value,str):
        raise ValueError('expected explicit unit string')
    return value.strip().translate(str.maketrans({'²':'^2','³':'^3','⁴':'^4','·':'*'}))


def validate_units(kind,supplied,*,outputs=False,model=False):
    table,inputs=CONTRACTS[kind]
    keys=set(table)
    if not isinstance(supplied,dict):
        raise ValueError(kind+' requires a units object')
    required=(keys-inputs if outputs else inputs if model else keys)
    missing=required-supplied.keys()
    if missing:
        raise ValueError(kind+' missing units '+', '.join(sorted(missing)))
    for key,item in supplied.items():
        if key not in keys or spelling(item)!=spelling(table[key]):
            raise ValueError(f"{kind} incompatible units for {key}: {item!r}, expected {table.get(key)!r}; no conversion")


def validate(kind,data,*,model=False):
    if not isinstance(data,dict):
        raise ValueError(kind+' model must be an object')
    _,inputs=CONTRACTS[kind]
    if not isinstance(data.get('params'),dict) or data['params'].keys()!=inputs:
        raise ValueError(kind+' unexpected or missing input parameters')
    # A bare {params,n} model inherits the documented fixed units. A protocol
    # must state every input and output unit, even if both solvers agree.
    if not model or 'units' in data:
        validate_units(kind,data.get('units'),model=model)
    extra=data.keys()-FIELDS
    if extra:
        raise ValueError('unsupported benchmark field: '+', '.join(sorted(extra)))
    if data.get('domain','benchmark' if model else None)!='benchmark':
        raise ValueError('expected benchmark domain')
    if data.get('constraints',CONSTRAINTS[kind])!=CONSTRAINTS[kind]:
        raise ValueError('unsupported constraint declaration for '+kind)
    limit={'beam':2048,'heat':4096}[kind]
    if type(data.get('n')) is not int or not 1<=data['n']<=limit:
        raise ValueError(f'{kind} mesh n must be an integer in [1,{limit}]')


def adapter(specs):
    pair=tuple(specs.get(k,{}).get('kind') for k in ('reference','solve','compare'))
    return {('formula','beam','contrast'):'beam',('heat_formula','heat','heat_test'):'heat'}.get(pair)


def revision(h,name,value):
    specs=h.snapshot()['tasks']
    if is_spectrum(specs) and name in ('protocol','model'):
        (spectrum if name=='protocol' else spectral_model)(value)
    kind=adapter(specs)
    if kind and name in ('model','protocol'):
        validate(kind,value,model=name=='model')


def audit(h):
    state=h.snapshot()
    if is_spectrum(state['tasks']):
        return spectrum_audit(h,state)
    kind=adapter(state['tasks'])
    if not kind:
        return []
    errors=[]
    sizes={}
    for name in ('protocol','model'):
        try:
            v=state['inputs'][name]
            data=h._verify(v['path'],v['sha256'])
            validate(kind,data,model=name=='model')
            sizes[name]=data['n']
        except (ValueError,KeyError,OSError) as e:
            errors.append(str(e))
    if len(set(sizes.values()))>1:
        errors.append('mesh mismatch: '+str(sizes))
    return errors
