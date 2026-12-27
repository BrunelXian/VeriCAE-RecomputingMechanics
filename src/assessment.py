"""Post-solve audit for the two benchmark families. This never feeds the blind inquiry."""
from . import units,beam
from .ledger import require


def evaluate(h,state=None):
    """Separate observables and the declared input actually assigned to the solver.

    The run ledger records what the worker was given. It does not attest how
    third-party code used those values. Compare only completed numerical attempts.
    """
    if state is None:
        state=h.snapshot()
    kind=units.adapter(state['tasks'])
    if not kind:
        return None
    versions=state['inputs']
    current={a['task']:a for a in state['attempts'] if not a['obsolete']}
    report=dict(adapter=kind,scope='registered solver inputs and numerical comparison, not physical validation',
                comparisons=[],pending_comparisons=[],verified_against_protocol=False)
    from .recheck import queue,BENCH
    audit=queue(h,state,current=True,kinds=BENCH)
    report['field_review']=dict(counts=audit['counts'],problems=audit['problems'],
                                scope='internal consistency of reported fields with assigned inputs')
    if audit['problems']:
        report['reason']='conflicting numerical records'
        return report
    for check,solver,key in [('compare','solve','model'),('recheck','rebuild','protocol')]:
        if (check not in state['status'] or state['status'][check]=='skipped' or
                (check=='recheck' and kind!='beam')):
            continue
        item=dict(comparison=check,solver=solver,status=state['status'][check],matched_inputs=None,
                  numerical_pass=None,verdict='unavailable')
        if item['status'] not in ('done','failed'):
            report['pending_comparisons'].append(item)
            continue
        report['comparisons'].append(item)
        if state['status'].get(solver)!='done':
            continue
        a=current[solver]
        ticket=h._verify(a['ticket'],a['ticket_hash'])
        assigned=[r for r in ticket['inputs'] if r.get('name')==key]
        require(assigned==[versions[key]],'solver input not current')
        b=current[check]
        ticket_check=h._verify(b['ticket'],b['ticket_hash'])
        require(versions['protocol'] in ticket_check['inputs'] and
                dict(task=solver,version=a['seq'],path=a['artifact'],sha256=a['digest']) in ticket_check['inputs'],
                'comparison not tied to current protocol and solve')
        calc=h._verify(b['artifact'],b['digest'])['delivery']
        actual=h._verify(a['artifact'],a['digest'])['delivery']['values']
        def value(name):
            v=versions[name]
            return h._verify(v['path'],v['sha256'])
        target,model=value('protocol'),value(key)
        required=target['params']
        differences={k:dict(protocol=required[k],solver=model['params'][k])
                     for k in required if required[k]!=model['params'][k]}
        grid=actual['mesh']['n']
        if grid!=target['n'] or grid!=model['n']:
            differences['n']=dict(protocol=target['n'],solver=model['n'],output=grid)
        if kind=='beam':
            length=model['params']['L']
            ratio=actual['tip']/length
            rotation=abs(actual['displacements'][-1]['theta_rad'])
            item['diagnostics']=dict(tip_over_span=ratio,abs_tip_rotation_rad=rotation,
                 length_over_depth=length/model['params']['h'],
                 midpoint_peak_vs_assigned_model_mm=beam.compare_field(model['params'],actual)['max_abs_mm'],
                 warning=('linear small-deflection assumption contradicted by order-one response'
                          if max(ratio,rotation)>=1 else 'check small displacement and slenderness separately'),
                 scope='No field tolerance or engineering applicability approval is inferred.')
        measured=calc['values']
        passed=None
        if measured:
            members={'beam':{'tip','force','moment','I'},
                     'heat':{'T_right','flux_left','flux_right','balance','max_free_residual',
                             'max_node_error','max_mid_error'}}[kind]
            require(set(measured)==members and all(type(v['ok']) is bool for v in measured.values()),
                    'unexpected observable set')
            passed=all(v['ok'] for v in measured.values())
            require(passed==(item['status']=='done'),'comparison status contradicts observables')
        else:
            require(item['status']=='failed','completed comparison without observations')
        item.update(differences=differences,numerical_pass=passed,matched_inputs=not differences,
                    protocol=versions['protocol'],solver_input=versions[key],solve_result=a['artifact'],
                    compare_result=b['artifact'],verdict=(
                        'no_valid_comparison' if passed is None else
                        'numerical_failure' if not passed else
                        'observations_only' if differences else 'matched'))
    report['verified_against_protocol']=bool(report['comparisons'] and
            report['comparisons'][-1]['verdict']=='matched')
    return report
