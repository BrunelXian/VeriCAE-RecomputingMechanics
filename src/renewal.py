"""Reconsider an investigation when its cited measurement has been replaced.

The plan records why the investigation was added. A decision on a later
checkout binds a new objective to the complete *current* input list. Never
copy the obsolete data into the new worker's handoff.
"""
from .hatchery import canonical

PREVIOUS='recheck_cited_versions'
SECOND='recheck_latest_decision'
POLICY='retain_revised_terms'
KIND='renewed_followup'
TEXT=('objective','reason','cost')
CHECK='all_followup_inputs'


def citations(state,task):
    for event in state['events']:
        if event['kind']!='plan':
            continue
        item=event['detail']
        if item['before'] and any(t['id']==task for t in item['added']):
            return item['evidence']['references']
    return {}


def changes(original,inputs):
    """Compare cited results alone. Direct inputs and extra dependencies are tracked separately."""
    current={i['task']:i for i in inputs if 'task' in i}
    rows=[]
    for name,old in sorted(original.items()):
        if name not in current:
            continue
        ref=current[name]
        new=dict(attempt=ref['version'],path=ref['path'],sha256=ref['sha256'])
        if new!=old:
            rows.append(dict(task=name,prior_attempt=old['attempt'],prior_sha256=old['sha256'],
                             current_attempt=ref['version'],current_sha256=ref['sha256']))
    return rows


def bind(specs,refs,inputs,receipts):
    """Bind every extra premise visible at plan time, preserving tasks still pending."""
    return {s['id']:dict(direct={k:inputs[k] for k in s['uses']},
                         other={k:receipts.get(k) for k in s['depends'] if k not in refs})
            for s in specs}


def additional(state,task,original,inputs,latest=None):
    """Rebuild the baseline at the plan, including for ledgers written before binding.

    New plans explicitly mark pending receipts. The first such receipt requires review.
    Older plans accepted the first receipt implicitly. Preserve that interpretation on replay.
    """
    if not original:
        return []
    spec=state['tasks'][task]
    names=set(spec['uses'])
    extra=set(spec['depends'])-original.keys()
    if not (names or extra):
        return []
    direct={}
    other={}
    if latest:
        for r in latest['evidence']:
            if r.get('name') in names:
                direct[r['name']]=r
            if r.get('task') in extra:
                other[r['task']]=dict(attempt=r['version'],path=r['path'],sha256=r['sha256'])
    else:
        bound=False
        for e in state['events']:
            x=e['detail']
            k=e['task']
            if e['kind']=='plan' and any(s['id']==task for s in x['added']):
                if x['evidence'].get('review_first'):
                    break
                bound=True
            if not bound and e['kind']=='input' and x['name'] in names:
                direct[x['name']]={field:x[field] for field in ('name','version','path','sha256')}
            if k in extra:
                if e['kind']=='invalidated' and not bound:
                    other.pop(k,None)
                if e['kind'] in ('done','failed') and (not bound or k not in other):
                    other[k]=dict(attempt=x['attempt'],path=x['artifact'],sha256=x['sha256'])
            if bound and other.keys()==extra:
                break
    result=[]
    for r in inputs:
        if 'name' in r:
            old=direct[r['name']]
            if canonical(old)!=canonical(r):
                result.append(dict(name=r['name'],prior_version=old['version'],current_version=r['version'],
                                   prior_sha256=old['sha256'],current_sha256=r['sha256']))
    for ref in inputs:
        if ref.get('task') in extra and ref['task'] not in other:
            result.append(dict(task=ref['task'],prior_attempt=None,prior_sha256=None,
                               current_attempt=ref['version'],current_sha256=ref['sha256']))
    return result+changes(other,inputs)


def proposal(state,task,inputs,original,*,attempt=None,legacy=False,previous_format=False,complete=True):
    """Reconstruct terms as of one attempt. Ledger replay must not read future decisions."""
    if attempt is None:
        attempt=1+sum(a['task']==task for a in state['attempts'])
    latest=None
    prior=original
    if not legacy:
        for event in state['events']:
            if event['task']==task and event['kind']=='decision':
                d=event['detail']
                if d['attempt']<attempt and d.get('basis')==KIND:
                    latest=d
        if latest:
            prior={r['task']:dict(attempt=r['version'],path=r['path'],sha256=r['sha256'])
                   for r in latest['evidence'] if r.get('task') in original}
    altered=changes(prior,inputs)
    extra=additional(state,task,original,inputs,latest) if complete else []
    if not altered and not latest and not extra:
        return None
    context={k:state[k] for k in ('paper','run','claim')}
    from .mission import ACCEPT,STOP,FORMAT
    spec=state['tasks'][task]
    result=dict(**context,task=task,changed=altered,inputs=inputs,objective='',reason='',cost='')
    if complete and original and (spec['uses'] or set(spec['depends'])-original.keys()):
        result.update(input_changes=extra,checked=CHECK)
    if not legacy:
        result.update(next_attempt=attempt,previous_objective=spec['objective'],previous_review=None)
        if latest:
            result.update(previous_objective=latest['reason'],
                          previous_review=dict(attempt=latest['attempt'],instance=latest['instance'],
                                               inputs=latest['evidence'],reason=latest['rationale']))
    if not legacy and not previous_format:
        result['form_version']=3
    prior_terms=latest if latest and 'accept' in latest else spec
    old=dict(accept=prior_terms['accept'].removesuffix(' '+FORMAT),stop=prior_terms['stop'])
    # Explicitly restoring the defaults also changes the terms. Never fall back to the
    # original custom accept/stop on the following checkout. Retain v2 for old ledgers.
    if old!=dict(accept=ACCEPT,stop=STOP) or (
            result.get('form_version')==3 and (prior_terms is not spec or
            spec.get('accept')!=ACCEPT+' '+FORMAT or spec.get('stop')!=STOP)):
        result.update(previous_terms=old,accept='',stop='')
    return result


def review(form,request):
    if not form:
        if request is not None:
            raise ValueError('renewal supplied without a changed citation')
        return None
    if not isinstance(request,dict):
        raise ValueError('cited evidence replaced or other input changed, inspect mission list and provide --renew PLAN.json')
    terms='previous_terms' in form
    selected={k:request.get(k) for k in (TEXT+('accept','stop') if terms else TEXT)}
    if not all(isinstance(t,str) and t.strip() for t in selected.values()):
        raise ValueError('renewal needs an objective, reason and cost, plus any custom acceptance and stop terms')
    if canonical({**form,**selected})!=canonical(request):
        raise ValueError('renewal disagrees with the current assignment, review latest inputs')
    record=dict(basis=KIND,reason=selected['objective'],rationale=selected['reason'],cost=selected['cost'],
                evidence=form['inputs'],changed=form['changed'])
    if 'input_changes' in form:
        record.update(input_changes=form['input_changes'],checked=CHECK)
    if 'next_attempt' in form:
        prev=form['previous_review']
        record.update(renewal_version=form.get('form_version',2),for_attempt=form['next_attempt'],
                      previous_instance=prev['instance'] if prev else None)
    if terms:
        from .mission import FORMAT
        record.update(accept=selected['accept']+' '+FORMAT,stop=selected['stop'])
    return record


def proposals(state):
    """Use the same consistent snapshot as the task list. Checkout repeats this under lock."""
    active={a['task']:a for a in state['attempts'] if not a['obsolete'] and a['artifact']}
    result={}
    for key,spec in state['tasks'].items():
        if spec['kind']!='native_review' or state['status'][key]!='ready':
            continue
        old=citations(state,key)
        if not old:
            continue
        current=[state['inputs'][name] for name in spec['uses']]
        for name in spec['depends']:
            item=active[name]
            current.append(dict(task=name,version=item['seq'],path=item['artifact'],sha256=item['digest']))
        value=proposal(state,key,current,old)
        if value:
            result[key]=value
    return result


def term_alerts(state):
    """Expose the known v2 implicit-reset ambiguity without rewriting an old receipt."""
    from .mission import ACCEPT,STOP,FORMAT
    last={}
    alerts=[]
    for e in state['events']:
        key=e['task']
        d=e['detail']
        if e['kind']!='decision' or d.get('basis')!=KIND:
            continue
        initial=state['tasks'][key]
        old=last.get(key,{})
        if (d.get('renewal_version')==2 and 'accept' not in d and
                old.get('accept')==ACCEPT+' '+FORMAT and old.get('stop')==STOP and
                (initial['accept']!=old['accept'] or initial['stop']!=old['stop'])):
            alerts.append(dict(task=key,attempt=d['attempt'],instance=d['instance'],
                          last_explicit=old['attempt'],reason='旧决定明确恢复通用条款，随后工单重新沿用最初的自定义条件。'))
        last[key]=d
    return alerts
