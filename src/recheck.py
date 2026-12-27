"""Re-evaluate machine-checkable evidence using the original, per-attempt assignment.

Read-only with respect to queues and attachments. No historic program or
operator command is loaded or executed. Called after checking the ledger.
"""
from collections import Counter
from . import measurement,modal,units
from .hatchery import canonical
from .ledger import require

BENCH=measurement.SOLVES | measurement.REFERENCES | {'contrast','heat_test'}
SPECTRUM={'limits','spectrum','print_precision'}
SUPPORTED=BENCH | SPECTRUM


def verify(kind,inputs,delivery):
    """Validate the contents of a numerical receipt, distinct from whether the study agreed."""
    expected_type=list if kind in ('spectrum','print_precision') else dict
    require(isinstance(delivery['values'],expected_type) and delivery['values'],
            'expected nonempty numerical output or an empty object for a failed worker')
    if kind in measurement.SOLVES | measurement.REFERENCES:
        return measurement.verify(kind,inputs,delivery)
    if kind=='spectrum':
        require(delivery['units']==units.FREQUENCY,'invalid external spectrum units')
        modal.verify_ordinals(delivery['values'],inputs['model'])
        return dict(scheme='ordinal count without reference targets',modes=sum(r['modes'] for r in inputs['model']))
    if kind=='print_precision':
        require(inputs['solve']['delivery']['units']==units.FREQUENCY,'incompatible source units')
        expected=modal.compare(inputs['solve']['delivery']['values'],inputs['protocol'])
        units.verify_spectrum_comparison(expected,delivery)
        return dict(scheme='weak-form mode windows',decisions=dict(Counter(v['decision'] for v in expected)))
    if kind=='limits':
        require(delivery['units']=='dimensionless','incompatible limit units')
        vals=delivery['values']
        checks=modal.preflight()
        for key in ('no_tip_first','classic_residual','static_limit'):
            measurement.check(vals[key],checks[key],'limit '+key,scale=1)
        return dict(scheme='clamped-beam limit')
    if kind in ('contrast','heat_test'):
        from .study import evaluate
        expected=evaluate(kind,inputs)
        for key in ('status','units','values'):
            require(canonical(expected[key])==canonical(delivery[key]),'comparison differs from frozen rule: '+key)
        return dict(scheme='recomputed comparison',passed=expected['status']=='done')
    raise ValueError('no detector for '+kind)


def evaluate(state,load,*,current=False,kinds=SUPPORTED):
    rows=[]
    problems=[]
    for a in state['attempts']:
        if current and a['obsolete']:
            continue
        name=a['task']
        kind=state['tasks'][name]['kind']
        row=dict(task=name,attempt=a['seq'],kind=kind,obsolete=bool(a['obsolete']),instance=a['instance'],
                 status=a['status'],ticket=a['ticket'],receipt=a['artifact'])
        rows.append(row)
        if not a['artifact']:
            row['outcome']='no_receipt'
        elif kind not in kinds:
            row['outcome']='outside_scope'
        else:
            try:
                ticket=load(a['ticket'])
                keys=[i['path'] for i in ticket['inputs']]
                row['inputs']=keys
                rec=load(a['artifact'])['delivery']
                if rec['status']=='failed' and rec['values']=={}:
                    row['outcome']='no_measurement'
                    continue
                data={(i.get('name') or i.get('task')):load(i['path']) for i in ticket['inputs']}
                row['details']=verify(kind,data,rec)
                row['outcome']='consistent'
            except (ValueError,ArithmeticError,KeyError,TypeError,OSError,IndexError,AttributeError) as e:
                row['outcome']='conflict'
                row['reason']=str(e)
                problems.append(f"{name}#{a['seq']} {e}")
    counts=dict(Counter(r['outcome'] for r in rows))
    return dict(paper=state['paper'],run=state['run'],claim=state['claim'],
          scope='current' if current else 'all attempts, including obsolete',
          interpretation='Internal consistency with each assignment. A correctly recorded failed comparison can be consistent.',
          supported=sorted(kinds),counts=counts,problems=problems,records=rows)


def queue(h,state,**kwargs):
    """Read the exact files referenced by this snapshot, with a second digest check."""
    lookup={ev['detail']['path']:ev['detail']['sha256'] for ev in state['events'] if ev['kind']=='input'}
    for a in state['attempts']:
        lookup[a['ticket']]=a['ticket_hash']
        if a['artifact']:
            lookup[a['artifact']]=a['digest']
    return evaluate(state,lambda path:h._verify(path,lookup[path]),**kwargs)
