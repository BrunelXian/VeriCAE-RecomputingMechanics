"""Reconstruct task state and evidence references from transactional events.

This is a consistency check of the local record. It does not authenticate
the operator, the worker's identity or the truth of a claimed measurement.
"""
from collections import Counter,defaultdict
from .dispatch import identifier
from .hatchery import canonical,_graph,accepts_failure,pending_status,tighten_guard


def require(condition,message):
    if not condition:
        raise ValueError('ledger: '+message)


def _prefix(before,state,attempts):
    """Only a separately preserved snapshot can attest to an earlier history."""
    replay(before)
    for field in ('paper','run','claim','created'):
        require(before[field]==state[field],'different baseline '+field)
    events=before['events']
    require(canonical(events)==canonical(state['events'][:len(events)]),'history diverges from baseline')
    for old in before['attempts']:
        key=old['task'],old['seq']
        require(key in attempts,f'lost baseline attempt {key}')
        mutable={'obsolete'} if not old['obsolete'] else set()
        if old['status']=='running':
            mutable.update(('ended','status','artifact','digest'))
        require(all(canonical(old[k])==canonical(attempts[key][k]) for k in old.keys()-mutable),
                f'changed baseline attempt {key}')


def _affected(roots,children):
    """Traverse the reverse edges known at this event, independently of the writer."""
    todo=list(roots)
    seen=set()
    while todo:
        task=todo.pop()
        if task not in seen:
            seen.add(task)
            todo.extend(children.get(task,()))
    return sorted(seen)


_PENDING=('waiting','blocked','ready','skipped')


def replay(state,load=None,*,before=None):
    """Check a snapshot, optionally against an independently trusted earlier one.

    A loader enables ticket, receipt and failure-value checks. A standalone
    snapshot cannot expose a self-consistent rewrite or a missing whole suffix.
    """
    try:
        return _replay(state,load,before)
    except (KeyError,IndexError,TypeError,AttributeError) as exc:
        raise ValueError(f'ledger: malformed record ({exc})') from exc


def _replay(state,load,before):
    attempts={(a['task'],a['seq']):a for a in state['attempts']}
    require(len(attempts)==len(state['attempts']),'duplicate attempt')
    require(all(type(seq) is int for _,seq in attempts),'attempt number')
    if before is not None:
        _prefix(before,state,attempts)
    for attr in ('job','instance','ticket'):
        require(len({a[attr] for a in attempts.values()})==len(attempts),'reused '+attr)
    counts=Counter()
    statuses={}
    specs={}
    inputs={}
    current={}
    observed={}
    superseded=set()
    expected={}
    seen={}
    pending={}
    renewals={}
    consumers=defaultdict(list)
    children=defaultdict(list)
    dirty=set()
    invalid=[]
    damaged=None
    input_paths=set()

    def waiting_states(key):
        spec=specs[key]
        status=pending_status(spec,statuses)
        if status!='ready' or not spec.get('failure_values'):
            return (status,),[]
        if load is None:
            # Only the receipt can establish whether the failed parent had values.
            return ('ready','skipped'),None
        absent=[]
        for dep in spec['failure_values']:
            a=attempts[current[dep]]
            if not accepts_failure(spec,load(a['artifact'])['delivery']['values']):
                absent.append(dict(task=dep,attempt=a['seq'],sha256=a['digest']))
        return (('skipped',) if absent else ('ready',)),absent

    def settled():
        # A transition can only change the pending decision for the task or its
        # immediate children. Each refresh in turn marks its own children dirty.
        for key in dirty:
            if statuses[key] in _PENDING:
                allowed,_=waiting_states(key)
                require(statuses[key] in allowed,f'missing refresh of {key}, expected {allowed}')
        dirty.clear()

    from . import renewal
    for eid,event in enumerate(state['events'],1):
        kind=event['kind']
        task=event['task']
        x=event['detail']
        def check(v,why):
            require(v,f'event {eid} ({task} {kind}): {why}')
        check(type(event['id']) is int and eid==event['id'],'out of sequence')
        check(not pending or (kind=='running' and task in pending),'unclaimed decision')
        check(not invalid or kind in ('invalidated','input','retry'),'orphan invalidation')
        check(damaged is None or kind in ('invalidated','input'),'unfinished input repair')
        # recover() records the whole group of interruptions before refreshing.
        same_group=kind=='interrupted' and eid>1 and state['events'][eid-2]['kind']=='interrupted'
        if kind not in _PENDING and not same_group:
            settled()
        if kind=='invalidated':
            check(task in specs,'unplanned invalidation')
            invalid.append((task,canonical(x['reason'])))
            continue
        # The invalidated rows precede their cause. Buffer them to preserve the
        # pre-transaction status (especially for retry), then apply the derived set.
        if kind=='input':
            name=identifier(x['name'])
            check(task is None and damaged in (None,name),'wrong input repair or task')
            old=inputs.get(name)
            check(type(x['version']) is int and x['version']==(old['version'] if old else 0)+1,'input revision')
            check(canonical(x['previous'])==canonical(old),'input predecessor')
            check(x['path'] not in input_paths,'reused input path')
            check(not old or damaged or x['sha256']!=old['sha256'],'unchanged input revision')
            affected=_affected(consumers.get(name,()),children)
            check(x['affected']==affected,f'affected list, expected {affected}')
        elif kind=='retry':
            check(statuses.get(task) in ('failed','interrupted'),'invalid retry root')
            affected=_affected([task],children)
        if kind in ('input','retry'):
            check([key for key,_ in invalid]==affected,f'invalidation block, expected {affected}')
            reason=canonical(x['reason'])
            check(all(r==reason for _,r in invalid),'invalidation reason')
            invalid.clear()
            for key in affected:
                if key in current:
                    prior=current.pop(key)
                    superseded.add(prior)
                    if observed[prior]=='running':
                        observed[prior]='interrupted'
                statuses[key]='waiting'
            dirty.update(affected)
            if kind=='input':
                inputs[name]={k:x[k] for k in ('name','version','path','sha256')}
                input_paths.add(x['path'])
                damaged=None
        elif kind=='plan':
            check(task is None,'unexpected plan task')
            check(x['before']==list(specs),'plan predecessor')
            cause=x.get('evidence')
            # Older explicitly linked failure plans named the observation but not its field.
            linked=isinstance(cause,dict) and set(cause)=={'task','attempt','sha256','cause'}
            incomplete=isinstance(cause,dict) and set(cause)=={'task','attempt','sha256'}
            for job in x['added']:
                field=job.get('observed_field')
                if field or ((linked or incomplete) and job.get('only_on_failure')):
                    check(linked,'incomplete failure citation')
                    dep=cause['task']
                    check(dep in current and statuses[dep]=='failed' and dep in job.get('only_on_failure',[]),
                          'unavailable failure citation')
                    prior=attempts[current[dep]]
                    check(type(cause['attempt']) is int and cause['attempt']==prior['seq'] and
                          cause['sha256']==prior['digest'],'failure citation at plan time')
                    if load is not None:
                        values=load(prior['artifact'])['delivery']['values']
                        # The historical cluster protocol stored the diagnostic under 'unresolved'.
                        # Never accept a coincidentally matching unrelated field such as bits or roots.
                        where=field or 'unresolved'
                        check(isinstance(values,dict) and where in values and
                              canonical(values[where])==canonical(cause['cause']),'wrong cited observation')
            if specs and any(i['kind']=='native_review' for i in x['added']):
                refs=x['evidence']['references']
                check(refs and all(set(i['depends']).intersection(refs) for i in x['added']),
                      'follow-up needs cited evidence')
                if x['evidence'].get('policy')=='all_cited_dependencies':
                    check(all(set(refs).issubset(i['depends']) for i in x['added']),
                          'cited evidence missing from dependencies')
                complete=x['evidence'].get('checked')==renewal.CHECK
                if complete or 'bound' in x['evidence']:
                    active={k:dict(attempt=a['seq'],path=a['artifact'],sha256=a['digest'])
                            for k,index in current.items() if statuses[k] in ('done','failed')
                            for a in (attempts[index],)}
                    baseline=renewal.bind(x['added'],refs,inputs,active)
                    check(complete and canonical(baseline)==canonical(x['evidence'].get('bound')),
                          'follow-up input binding at plan time')
                for added in x['added']:
                    if added['kind']=='native_review':
                        renewals[added['id']]=(refs,x['evidence'].get('revision_policy'),complete)
                for name,cite in refs.items():
                    check(name in current and statuses[name] in ('done','failed'),'unavailable citation')
                    a=attempts[current[name]]
                    check(cite==dict(attempt=a['seq'],path=a['artifact'],sha256=a['digest']),
                          'citation mismatch')
            for item in x['added']:
                key=item['id']
                check(key not in specs,'duplicate assignment')
                specs[key]=item
                statuses[key]='waiting'
                dirty.add(key)
                for source in item['uses']:
                    consumers[source].append(key)
                for dep in item['depends']:
                    children[dep].append(key)
            check(x['after']==list(specs),'plan order')
            _graph(specs,inputs)
        elif kind=='damaged':
            damaged=x['name']
            check(task is None and damaged in inputs and canonical(inputs[damaged])==canonical(x['previous']),
                  'unknown damaged input')
        else:
            check(task in specs,'task not planned')
            prev=statuses[task]
            spec=specs[task]
            if kind=='failure_guard':
                specs[task]=tighten_guard(spec,x['dependencies'],x.get('form'),x['reason'],prev)
                _graph(specs,inputs)
                dirty.add(task)
            elif kind in _PENDING:
                check(x['previous']==prev and prev in _PENDING and kind!=prev,'previous state')
                allowed,absent=waiting_states(task)
                check(task in dirty and kind in allowed,'dependency decision')
                if absent is not None:
                    check(canonical(x.get('missing_values',[]))==canonical(absent),'missing or inconsistent failure evidence')
                statuses[task]=kind
                dirty.discard(task)
                dirty.update(children.get(task,()))
            elif kind=='decision':
                check(task not in pending and prev=='ready','decision outside claim')
                pending[task]=x
            elif kind=='running':
                check(prev=='ready' and task not in current and 'ready' in waiting_states(task)[0],'not claimable')
                counts[task]+=1
                key=task,counts[task]
                a=attempts.get(key)
                check(a is not None and type(x['attempt']) is int and key[1]==x['attempt'],'missing or out-of-order attempt')
                check(all(x[k]==a[k] for k in ('instance','job','executor','expires','ticket')),'claim fields')
                refs=[inputs[n] for n in spec['uses']]
                for dep in spec['depends']:
                    check(statuses[dep]=='done' or
                          statuses[dep]=='failed' and dep in spec.get('inspect_failed',[]),'dependency status')
                    check(dep not in spec.get('only_on_failure',[]) or statuses[dep]=='failed','guard')
                    u=attempts[current[dep]]
                    refs.append(dict(task=dep,version=u['seq'],path=u['artifact'],sha256=u['digest']))
                expected[key]=refs
                if task in pending:
                    seen[key]=pending.pop(task)
                    check(seen[key]['instance']==a['instance'] and seen[key]['attempt']==a['seq'],'decision instance')
                if 'observed_field' in spec:
                    current_choice=seen.get(key,{})
                    check(current_choice.get('basis')=='observed_failure' and
                          current_choice.get('field')==spec['observed_field'] and
                          canonical(current_choice.get('evidence'))==canonical(refs),
                          'missing decision for current measured failure')
                if task in renewals:
                    prior,policy,complete=renewals[task]
                    decision=seen.get(key,{})
                    strict=policy in (renewal.POLICY,renewal.SECOND,renewal.PREVIOUS)
                    legacy=policy not in (renewal.POLICY,renewal.SECOND) and 'renewal_version' not in decision
                    previous_format=policy!=renewal.POLICY and decision.get('renewal_version')==2
                    form=renewal.proposal(state,task,refs,prior,attempt=a['seq'],legacy=legacy,
                                          previous_format=previous_format,complete=complete or decision.get('checked')==renewal.CHECK)
                    if decision.get('basis')==renewal.KIND:
                        check(form is not None,'renewal without changed evidence')
                        request=dict(form,objective=decision['reason'],reason=decision['rationale'],cost=decision['cost'])
                        if 'previous_terms' in form:
                            from .mission import FORMAT
                            request.update(accept=decision['accept'].removesuffix(' '+FORMAT),stop=decision['stop'])
                        expected_decision=renewal.review(form,request)
                        check(canonical(decision)==canonical(dict(expected_decision,attempt=a['seq'],instance=a['instance'])),
                              'renewal references do not match supplied data')
                    elif strict:
                        check(form is None,'missing renewal of changed citation')
                current[task]=key
                statuses[task]=observed[key]='running'
            elif kind in ('done','failed','interrupted'):
                check(prev=='running','finish outside lease')
                key=current[task]
                a=attempts[key]
                check(type(x['attempt']) is int and a['seq']==x['attempt'],'wrong completion')
                if kind=='interrupted':
                    check(x['instance']==a['instance'],'wrong interruption instance')
                    if 'trigger' in x:
                        check(x['executor']==a['executor'] and x['trigger'] in ('lease_expired','confirmed_worker_exit')
                              and isinstance(x['reason'],str) and x['reason'].strip(),'interruption attribution')
                        if x['trigger']=='lease_expired':
                            check(event['at']>=a['expires'] and x['reason']=='lease expired','lease not expired')
                else:
                    check(x['artifact']==a['artifact'] and x['sha256']==a['digest'],'completion fields')
                    if 'intake_retry' in x:
                        retry=x['intake_retry']
                        check(specs[task]['kind']=='native_review' and a['executor']=='session_handoff'
                              and type(retry['spelling_changed']) is bool and len(retry['staged_sha256'])==64
                              and retry['command']['exit_code']==0 and retry['command']['argv'],
                              'resumed host intake')
                statuses[task]=observed[key]=kind
                dirty.update(children.get(task,()))
            else:
                check(False,'unsupported event')
    require(not pending,'unclaimed decision')
    require(not invalid and damaged is None,'unfinished invalidation or input repair')
    settled()
    require(canonical(inputs)==canonical(state['inputs']),'current inputs')
    require(canonical(specs)==canonical(state['tasks']),'task definitions')
    require(statuses==state['status'],'current statuses')
    require(attempts.keys()==observed.keys(),'attempt set')
    for key,a in attempts.items():
        require(type(a['obsolete']) is int and a['obsolete']==int(key in superseded),f'visibility of {key}')
        require(a['status']==observed[key],f'final state of {key}')
        require((a['status'] in ('done','failed'))==bool(a['artifact'])==bool(a['digest']),f'promotion of {key}')
        require((a['status']=='running')==(a['ended'] is None),f'closing time of {key}')
        if load is None:
            continue
        t=load(a['ticket'])
        require(all(t[k]==state[k] for k in ('paper','run','claim')),f'ticket context of {key}')
        require(all(t[k]==a[k] for k in ('task','instance','job','executor')) and t['attempt']==a['seq'],
                f'ticket identity of {key}')
        require(t['ticket_path']==a['ticket'] and t['write_scope']==a['ticket'].rsplit('/',1)[0]+'/out',
                f'ticket scope of {key}')
        require(t['kind']==specs[a['task']]['kind'] and t['depends']==specs[a['task']]['depends'],
                f'ticket function of {key}')
        require(t.get('receipt_check')==specs[a['task']].get('receipt_check'),f'numerical receipt rule of {key}')
        require(canonical(t['inputs'])==canonical(expected[key]),f'inputs at checkout of {key}')
        if key in seen:
            require(t.get('objective')==seen[key].get('reason'),f'changed decision objective for {key}')
            if seen[key].get('basis')=='observed_failure':
                decision=seen[key]
                require(canonical(decision['evidence'])==canonical(expected[key]) and len(expected[key])==1,
                        f'failure reference of {key}')
                ref=expected[key][0]
                require(ref['task'] in specs[a['task']].get('only_on_failure',[]),f'unguarded reference of {key}')
                previous=load(ref['path'])['delivery']
                require(previous['status']=='failed' and previous['attempt']==ref['version'] and
                        previous['task']==ref['task'] and decision['field'] in previous['values'] and
                        canonical(previous['values'][decision['field']])==canonical(decision['observation']),
                        f'failure observation of {key}')
            for name in ('accept','stop'):
                if name in seen[key]:
                    require(t[name]==seen[key][name],f'changed assignment terms for {key}')
            require(t.get('decision')=={k:v for k,v in seen[key].items() if k not in ('attempt','instance')},
                    f'decision for {key}')
        else:
            require('decision' not in t,f'unregistered checkout decision for {key}')
            if t['kind']=='native_review':
                require(t['objective']==specs[a['task']]['objective'],f'native task objective of {key}')
        if not a['artifact']:
            continue
        r=load(a['artifact'])
        d=r['delivery']
        require(r.get('receipt_check')==t.get('receipt_check'),f'numerical check of {key}')
        require(r['ticket_hash']==a['ticket_hash'] and r['source']==t['write_scope']+'/delivery.json',
                f'receipt scope of {key}')
        require(all(t[k]==d[k] for k in ('task','attempt','job','paper','run','claim','instance')),
                f'delivery identity of {key}')
        require(observed[key]==d['status'] and set(d['artifacts'])==r['artifact_hashes'].keys(),
                f'delivery files of {key}')
        require(canonical(expected[key])==canonical(d['evidence']['inputs']),f'provenance of {key}')
        require(r['artifact_hashes']['raw.json']==d['evidence']['raw_sha256'],f'raw digest of {key}')
        if t['kind']=='native_review':
            from .mission import verify_import
            verify_import(t,load(t['write_scope']+'/host_result.json'),d,r['artifact_hashes'])
    return dict(events=len(state['events']),inputs=len(inputs),tasks=len(specs),
                attempts=len(attempts),obsolete=len(superseded),status=dict(Counter(statuses.values())))
