"""Scope a comparison to its declared model, observations and evidence.

Amounts are decimal spellings or exact fractions. No solver or filesystem I/O.
The caller must obtain provenance and stability independently of agreement.
"""
from decimal import Decimal
from fractions import Fraction


_REVIEW = '先核对来源、转录、版本、单位和观测量，再按独立证据查模型假设和数值收敛。'
_SUPPORT = {
    'observation': 'observed_only',
    'same_table': 'same_table_only',
    'holdout': 'holdout_only',
    'continuous_bound': 'point_with_supplied_bound_only',
}


def _amount(value):
    if type(value) not in (int, float, Decimal, Fraction, str):
        raise ValueError('expected a finite number')
    try:
        return Fraction(str(value))
    except (ValueError, ZeroDivisionError) as exc:
        raise ValueError('expected a finite decimal or fraction') from exc


def _nonnegative(value):
    value = _amount(value)
    if value < 0:
        raise ValueError('negative tolerance or uncertainty')
    return value


def _label(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError('missing label or unit')
    return value


def _window(error, limit):
    lo, hi = error
    if hi <= limit:
        return 'compatible'
    return 'different' if lo > limit else 'uncertain'


def quadrature_check(*, low, high, absolute_tolerance, unit):
    """Compare two readings of the same integral in the same unit.

    Agreement of two rules cannot certify their accuracy. A conflict puts
    the evidence on hold, even when one reading matches the paper exactly.
    """
    limit = _nonnegative(absolute_tolerance)
    difference = abs(_amount(high) - _amount(low))
    return dict(status='conflict' if difference > limit else 'consistent',
                low=str(low), high=str(high), difference=str(difference),
                absolute_tolerance=str(absolute_tolerance), unit=_label(unit))


def assess(*, prediction, reference, observable, unit, tolerance, scale,
           provenance='unknown', stability='unknown', evidence='observation',
           execution='completed', prediction_relative=0, reference_half_width=0,
           source=None, assumptions=(), display_places=None, quadrature=None):
    """Evaluate a point and the full closed perturbation box, retaining both.

    Relative tolerances are fractions of the reference. The reference
    interval must exclude zero. Absolute comparisons also allow zero.
    Input values must already use a common unit and observation definition.
    """
    if (scale not in ('absolute', 'relative') or evidence not in _SUPPORT or
            execution not in ('completed', 'failed', 'incomplete') or
            provenance not in ('verified', 'unknown', 'rejected') or
            stability not in ('stable', 'unstable', 'unknown')):
        raise ValueError('unknown scientific protocol or status')
    if display_places is not None and (type(display_places) is not int or display_places < 0):
        raise ValueError('invalid display precision')
    if not isinstance(assumptions, (list, tuple)):
        raise ValueError('provide the model assumptions as a list')
    limit = _nonnegative(tolerance)
    relative = _nonnegative(prediction_relative)
    width = _nonnegative(reference_half_width)
    protocol = dict(observable=_label(observable), unit=_label(unit),
                    source=None if source is None else _label(source),
                    assumptions=[_label(x) for x in assumptions], display_places=display_places,
                    scale=scale, denominator='reference' if scale == 'relative' else None,
                    tolerance=str(tolerance), prediction_relative=str(prediction_relative),
                    reference_half_width=str(reference_half_width), evidence=evidence)
    report = dict(execution=execution, delivery=provenance, stability=stability,
                  comparison='unassessed', nominal='unassessed', support='insufficient',
                  protocol=protocol, cause='undetermined', facts={}, next='核对交付与输入绑定。')
    if execution != 'completed':
        report.update(next='保留执行记录，核查缺失或失败的步骤。')
        return report
    if prediction is None or reference is None:
        report.update(comparison='missing', next='补齐同一观测量的计算值和参照。')
        return report
    p, r = _amount(prediction), _amount(reference)
    if provenance != 'verified':
        return report
    delta = abs(p) * relative
    pbox = (p - delta, p + delta)
    rbox = (r - width, r + width)
    report['facts'] = dict(prediction=str(prediction), reference=str(reference),
                           prediction_interval=list(map(str, pbox)),
                           reference_interval=list(map(str, rbox)))
    if scale == 'relative' and r == 0:
        report.update(comparison='undefined', next='相对差分母为零，核查预登记零值规则。')
        return report

    def signed(a, b):
        return a / b - 1 if scale == 'relative' else a - b

    point = abs(signed(p, r))
    report['facts']['absolute_error'] = str(point)
    report['nominal'] = _window((point, point), limit)
    if scale == 'relative' and rbox[0] <= 0 <= rbox[1]:
        report.update(comparison='undefined', next='参照区间含零，核查预登记零值规则。')
        return report
    corners = [signed(a, b) for a in pbox for b in rbox]
    lower = 0 if min(corners) <= 0 <= max(corners) else min(map(abs, corners))
    bounds = (lower, max(map(abs, corners)))
    report['facts']['absolute_error_interval'] = list(map(str, bounds))
    report['comparison'] = _window(bounds, limit)
    if quadrature is not None:
        report['quadrature'] = quadrature_check(**quadrature)
        if report['quadrature']['status'] == 'conflict':
            report.update(stability='unstable', next='暂停采信该积分，检查求积阶次及独立积分界。')
            return report
    if stability == 'unstable':
        report.update(next='先查数值稳定性，保留两次读数。')
    elif report['comparison'] == 'different':
        report.update(next=_REVIEW)
    elif report['comparison'] == 'uncertain':
        report.update(next='区间跨越容差边界，保留初判并核对精度和扰动依据。')
    else:
        report.update(support=_SUPPORT[evidence], next='保留适用范围，数值相容不能确定作者方法。')
    return report


def spectral_assessment(rows, protocol):
    """Summarize verified weak-form rows. The caller checks the physical model."""
    absolute, relative = (_nonnegative(protocol[k]) for k in ('atol', 'rtol'))
    for row in rows:
        cert = row.get('certificate', {})
        if cert.get('certified') is not True:
            raise ValueError('missing spectral certificate')
        lo, hi = _amount(cert['lo']), _amount(cert['hi'])
        center = _amount(row['reference'])
        if not lo < hi or center <= 0:
            raise ValueError('invalid spectral interval')
        bound = absolute + relative * center
        distance = (max(0, lo-center, center-hi), max(abs(lo-center), abs(hi-center)))
        expected = {'different': False, 'uncertain': None, 'compatible': True}[_window(distance, bound)]
        if row['ok'] is not expected:
            raise ValueError('verdict conflicts with spectral interval')
    different = sum(r['ok'] is False for r in rows)
    uncertain = sum(r['ok'] is None for r in rows)
    inside = sum(r['ok'] is True for r in rows)
    if not rows:
        raise ValueError('missing or invalid spectral decisions')
    comparison = 'different' if different else 'uncertain' if uncertain else 'compatible'
    next_step = _REVIEW if different else '回收'
    if uncertain:
        next_step = (_REVIEW if different else '') + '未决项需更窄的数值夹界。'
    return dict(execution='completed', delivery='internally_checked',
                stability='certified_intervals_for_model', comparison=comparison,
                support='selected_cells_only' if inside else 'insufficient',
                facts=dict(total=len(rows), compatible=inside, different=different, uncertain=uncertain),
                protocol=dict(observable='sqrt(Omega)', unit='1', reference=protocol.get('reference'),
                              source=protocol.get('source'), version=protocol.get('version'),
                              atol=protocol['atol'], rtol=protocol['rtol'],
                              window='atol + rtol * reference', precision=protocol.get('justification'),
                              assumptions=['无量纲刚性端体悬臂梁，按模态升序比较']),
                cause='undetermined',
                possible=['转录或版本差异', '观测量或单位差异', '模型假设差异', '数值收敛差异']
                         if different else [],
                excluded=['已认证区间完全落在窗外的项，不会因在该区间内选点而相容。'] if different else [],
                missing=['缺少独立原文核读或逐阶停机证据，不能从差值确定责任。'] if different else [],
                next=next_step)
