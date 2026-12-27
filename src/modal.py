"""Exact uniform cantilever boundary determinant in lambda = sqrt(Omega).

At X=0 a clamped basis is cosh(kX)-cos(kX), sinh(kX)-sin(kX).
Using the eccentric body mass at X=1, eliminate the two amplitudes.
Scale the determinant by 2 k**5 cosh(k), retaining the limit at k=0.
There are no poles on the positive real axis. No reference data are used.
"""
from math import cos, sin, tanh, cosh, isfinite, fsum


def determinant(k, mu, gamma, delta):
    c, s, th, sech = cos(k), sin(k), tanh(k), 1.0 / cosh(k)
    return fsum((sech + c, mu*k*(c*th - s),
                 -2*mu*delta*k**2*th*s,
                 -mu*(delta**2 + gamma**2)*k**3*(c*th + s),
                 (mu*gamma*k*k)**2*(sech - c)))


def bisect(f, a, b, tol=2e-13):
    fa, fb = f(a), f(b)
    if not isfinite(fa) or not isfinite(fb) or fa * fb > 0:
        raise ArithmeticError('invalid bracket')
    if fa == 0:
        return a,a
    if fb == 0:
        return b,b
    for i in range(100):
        if b-a <= tol:
            return a,b
        mid = (a+b)/2
        fm = f(mid)
        if not isfinite(fm):
            raise ArithmeticError('non-finite determinant')
        if fm == 0:
            return mid,mid
        if (fa > 0) == (fm > 0):
            a,fa = mid,fm
        else:
            b,fb = mid,fm
    raise ArithmeticError('bisection limit')


def roots(mu, gamma, delta, count, step=0.01):
    if any(isinstance(v,bool) or not isinstance(v,(int,float)) or
           not isfinite(v) or not 0<=v<=100 for v in (mu,gamma,delta)):
        raise ValueError('require finite nonnegative parameters up to 100')
    if type(count) is not int or not 1<=count<=10:
        raise ValueError('1 to 10 modes')
    if not 1e-4<=step<=0.1:
        raise ValueError('step out of supported range')
    def f(x):
        return determinant(x,mu,gamma,delta)
    found = []
    a, fa = 0.0, f(0.0)
    for j in range(1,int(40/step)+1):
        b = step*j
        fb = f(b)
        if fa*fb < 0 or fb == 0:
            lo,hi = bisect(f,a,b)
            x = (lo+hi)*0.5
            found.append(dict(mode=len(found)+1, value=x, Omega=x*x, initial=[a,b],
                              bracket=[lo,hi], scaled_det=f(x), endpoint_det=[f(lo),f(hi)]))
            if len(found)==count:
                return found
        a, fa = b,fb
    raise ArithmeticError('not enough sign changes')


def calculate(params, modes):
    mu,gamma,delta = (params[k] for k in ('mu','gamma','delta'))
    fine = roots(mu,gamma,delta,modes,0.01)
    coarse = roots(mu,gamma,delta,modes,0.02)
    disagreement = max(abs(a['value']-b['value']) for a,b in zip(fine,coarse,strict=True))
    if disagreement > 1e-10:
        raise ArithmeticError('scan is not stable')
    return dict(parameters=dict(mu=mu,gamma=gamma,delta=delta),roots=fine,check=coarse,
                check_delta=disagreement,units='dimensionless',observable='sqrt(Omega)')


def preflight():
    # Dimensionless tip kinetic quadratic form v^T M v is nonnegative:
    # mu*((y+delta*t)^2 + gamma^2*t^2). No external work for free vibrations.
    k = roots(0,0,0,1)[0]['value']
    limits = dict(no_tip_first=k, classic_residual=abs(cos(k)*cosh(k)+1),
                  static_limit=determinant(0,1,1,0.4),
                  energy='μ[(Y+δθ)²+γ²θ²]≥0 for μ≥0; no external work',
                  units='ρAω²l⁴/(EI)=(M/L)T⁻²L⁴/(ML³T⁻²)=1')
    if not (1.87<k<1.88 and limits['classic_residual']<1e-11 and limits['static_limit']==2):
        raise ArithmeticError('limit check failed')
    return limits


def _validate_row(result,params,modes):
    from .units import finite,ratios
    if (not isinstance(result,dict) or result.get('units')!='dimensionless'
            or result.get('observable')!='sqrt(Omega)'):
        raise ValueError('incompatible spectrum unit or observable')
    ratios(result['parameters'])
    if result['parameters'] != params:
        raise ValueError('parameters differ')
    if result.keys()-{'parameters','units','observable','roots','check','check_delta'}:
        raise ValueError('unexpected spectrum fields')
    repeat='check' in result

    def validate_scan(scan):
        if not isinstance(scan,list) or len(scan)!=modes:
            raise ValueError('incorrect mode count')
        last=0
        for i,v in enumerate(scan,1):
            if (not isinstance(v,dict) or type(v.get('mode'))!=int or v['mode']!=i
                    or not finite(v.get('value')) or not last<v['value']<=40):
                raise ValueError('invalid spectrum root ordering')
            last=v['value']
            if v.keys()-{'mode','value','bracket','initial','Omega','scaled_det','endpoint_det'}:
                raise ValueError('unexpected spectrum root fields')
            if repeat and ('Omega' not in v or 'bracket' not in v):
                raise ValueError('scan repeat requires brackets and Omega')
            for name in ('initial','bracket'):
                if name in v:
                    pair=v[name]
                    if (not isinstance(pair,list) or len(pair)!=2 or not all(finite(x) for x in pair)
                            or not 0<=pair[0]<=last<=pair[1]<=40):
                        raise ValueError('reported spectrum estimate outside its own '+name)
            if 'bracket' in v and 'initial' in v:
                a,b=v['initial']
                x,y=v['bracket']
                if not a<=x<=y<=b:
                    raise ValueError('reversed nesting of spectrum brackets')
            if 'Omega' in v and (not finite(v['Omega']) or v['Omega']!=last*last):
                raise ValueError('inconsistent derived Omega')
            # Optional diagnostics refer specifically to our scaled determinant,
            # in binary64. A different normalization belongs in an attachment.
            if 'scaled_det' in v and (not finite(v['scaled_det']) or
                    v['scaled_det']!=determinant(last,**params)):
                raise ValueError('inconsistent scaled determinant')
            if 'endpoint_det' in v:
                ds=v['endpoint_det']
                if ('bracket' not in v or not isinstance(ds,list) or len(ds)!=2 or
                        not all(finite(d) for d in ds) or
                        ds!=[determinant(k,**params) for k in v['bracket']] or ds[0]*ds[1]>0):
                    raise ValueError('inconsistent bracket determinant')

    validate_scan(result.get('roots'))
    if repeat:
        validate_scan(result['check'])
        diff=max(abs(a['value']-b['value']) for a,b in zip(result['roots'],result['check'],strict=True))
        if diff>1e-10:
            raise ValueError('spectrum scans disagree')
    if 'check_delta' in result and (not repeat or not finite(result['check_delta'])
                                   or result['check_delta']!=diff):
        raise ValueError('inconsistent spectrum repeat difference')


def verify_ordinals(raw,model):
    """No reference values enter this check of an external solver assignment."""
    from .units import spectral_model
    from .spectral_window import compare as certify_window
    spectral_model(model)
    if not isinstance(raw,list) or len(raw)!=len(model):
        raise ValueError('missing spectral rows')
    for result,entry in zip(raw,model):
        _validate_row(result,**entry)
        for root in result['roots']:
            x=root['value']
            # Center on the submitted value: an independently enclosed root
            # must exist within this neighbourhood, at the requested index.
            r=certify_window(result['parameters'],root['mode'],x,x,1e-10,0)
            if r['ok'] is not True:
                raise ValueError('unconfirmed ordinal')


def compare(raw, protocol):
    from .units import spectrum
    from .spectral_window import compare as certify_window
    model=spectrum(protocol)
    tests=[]
    if not isinstance(raw,list):
        raise ValueError('spectrum results must be a list')
    for result,row,entry in zip(raw,protocol['rows'],model,strict=True):
        _validate_row(result,**entry)
        for i,(root,target) in enumerate(zip(result['roots'],row['target'],strict=True),1):
            last=root['value']
            checked=certify_window(result['parameters'],i,last,target,protocol['atol'],protocol['rtol'])
            tests.append(dict(**result['parameters'],n=row['n'],mode=i,reference=target,**checked,
                              extension=row.get('extension',False)))
    return tests
