"""Operator-bridged research tickets in the same recoverable queue as numerical tasks.

Nothing here invokes a model, invokes a shell or executes a worker-supplied command.
A task supplies only registered JSON inputs. The worker writes a host_result.json,
raw.json and any disclosed files. The operator records the observed host identity.
"""
import argparse
from pathlib import Path
import json
import sys
import os
from uuid import uuid4
from .dispatch import identifier,digest,read_numeric,write,now
from .hatchery import Hatchery,canonical,_graph
from .host import checked,validate_delivery,verify_declared
from .ledger import require
from . import renewal

KIND='native_review'
EXECUTOR='session_handoff'
ACCEPT='逐项可核验。'
STOP='到期前交付，不得转派，不读其他文件。'
FORMAT=('out 已为本次写目录。交 raw.json、host_result.json、列出的其他相对文件。host_result.json 含任务单相同 '
        'paper,run,claim,task,attempt,instance,job，状态 status=done/failed，artifacts 为含 raw.json 的产物列表，'
        'values 与 raw.json 等价，sha256 为每个产物摘要，另含 evidence,method,units,gaps,anomalies,assumptions,'
        'hypothesis,next,commands，每个操作含 command 和 exit_code。禁止自己写 delivery.json 或操作队列。')


def checks(h,state):
    from .study import validate_roles
    errors=h.verify(state)
    try:
        validate_roles(state['tasks'])
    except ValueError as exc:
        errors.append(str(exc))
    return errors


def guard(h):
    """Call from inside the plan, checkout or promotion transaction."""
    errors=checks(h,h._snapshot())
    if errors:
        raise ValueError('mission blocked before commit: '+str(errors[:2]))


def tasks(request):
    require(all(isinstance(request[k],str) and request[k].strip() for k in ('reason','cost'))
            and isinstance(request['tasks'],list) and request['tasks'] and request['evidence'],
            'decision or tasks missing')
    actions=[]
    for t in request['tasks']:
        require('kind' not in t or t['kind']==KIND,'host work only')
        require(all(k in ('id','objective','uses','depends','accept','stop','kind','inspect_failed','only_on_failure')
                    for k in t),'unknown task metadata')
        actions.append(dict({'uses':[],'depends':[],'stop':STOP},**t,
                     **({} if 'kind' in t else {'kind':KIND})))
        actions[-1]['accept']=t.get('accept',ACCEPT)+' '+FORMAT
    return actions


def create(root,request,run=None):
    supplies=request['inputs']
    require(isinstance(supplies,dict),'invalid supplies')
    run=run or request.get('run') or 'mission-'+uuid4().hex[:10]
    require(request.get('run',run)==run,'foreign run')
    context={'run':run,'paper':request['paper'],'claim':request['claim']}
    for key in supplies:
        identifier(key)
        data=supplies[key]
        if isinstance(data,dict):
            require(all(data.get(k,v)==v for k,v in context.items()),'foreign input context')
    require(len({k.casefold() for k in supplies})==len(supplies),'duplicate inputs')
    moves=tasks(request)
    specs={identifier(t['id']):t for t in moves}
    require(len({t.casefold() for t in specs})==len(moves),'duplicate tasks')
    _graph(specs,supplies)
    canonical(request)
    with Hatchery.create(root,request['paper'],run,request['claim']) as h:
        for key,value in supplies.items():
            h.put(key,value,'host study input')
        h.plan(moves,request['reason'],cost=request['cost'],evidence=request['evidence'])
        return h.base


def add(h,request):
    require(all(request[k]==h.meta[k] for k in ('paper','run','claim')),'foreign plan')
    orders=tasks(request)
    require(isinstance(request['from'],list),'expected an evidence list')
    need=set(request['from'])
    require(len(need)==len(request['from']),'duplicate reference')
    require(need and all(need.issubset(t['depends']) for t in orders),
            'each follow-up must depend on every citation; use separate plans for separate inputs')
    # Freeze references under the same SQLite write lock as the plan event.
    citations={}
    bound={}
    def link(specs):
        from .study import validate_roles
        validate_roles(specs)
        guard(h)
        for key in sorted(need):
            a=h._load_attempt(key)
            require(a is not None and a['artifact'] and key in specs,'evidence not received '+key)
            h.result(key)
            citations[key]=dict(attempt=a['seq'],path=a['artifact'],sha256=a['digest'])
        # A name alone cannot identify which result the author of an old draft saw.
        revised=any(a['task'] in need and a['obsolete'] and a['artifact'] for a in h._snapshot()['attempts'])
        require(not revised or 'expected' in request,
                'cited task has multiple receipts, bind expected to the matching entries of list.receipts')
        if 'expected' in request:
            require(canonical(request['expected'])==canonical(citations),'proposal cites an outdated receipt')
        state=h._snapshot()
        available={a['task']:dict(attempt=a['seq'],path=a['artifact'],sha256=a['digest'])
                   for a in state['attempts'] if not a['obsolete'] and a['artifact']}
        bound.update(renewal.bind(orders,citations,state['inputs'],available))
        extra_inputs={name:ref for item in bound.values() for name,ref in item['direct'].items()}
        extra_deps={name:ref for item in bound.values() for name,ref in item['other'].items()}
        require('expected_inputs' in request or all(r['version']==1 for r in extra_inputs.values()),
                'direct input revised, bind expected_inputs from list.inputs')
        require('expected_other' in request or not extra_deps,
                'other dependency requires expected_other from list.receipts or null if pending')
        for field,data in [('expected_inputs',extra_inputs),('expected_other',extra_deps)]:
            require(field not in request or canonical(request[field])==canonical(data),'outdated '+field)
    h.plan(orders,request['reason'],cost=request['cost'],
           evidence=dict(references=citations,assessment=request['evidence'],policy='all_cited_dependencies',
                         revision_policy=renewal.POLICY,checked=renewal.CHECK,bound=bound,review_first=True),validate=link)


def issue(h,task,seconds=900,*,renew=None):
    def describe(current,key,specs,inputs):
        guard(current)
        state=current._snapshot()
        prior=renewal.citations(state,key)
        return renewal.review(renewal.proposal(state,key,inputs,prior),renew)
    t=h.claim(task,executor=EXECUTOR,seconds=seconds,kinds={KIND},describe=describe)
    return dict(home=h.base.as_posix(),ticket=t['ticket_path'],write_scope=t['write_scope'],instance=t['instance'],
                created=t['created'],budget=t['budget'],operator_action='在宿主中派给独立上下文，结束后按真实实例标识签收。')


def verify_import(t,worker,body,files):
    """Reconcile the operator's copy with the original worker response and manifest."""
    ev=body['evidence']
    require(t['executor']==EXECUTOR and t['kind']==KIND,'host assignment mismatch')
    require(worker.get('job')==t['job'] and validate_delivery(t,worker)==body['status']
            and body['status'] in ('done','failed'),'host result mismatch')
    require(ev['host'].strip() and ev['decision'].strip() and ev['started']==t['created'],
            'unidentified host or decision')
    require(files['host_result.json']==ev['host_result'] and
            body['artifacts']==['host_result.json',*worker['artifacts']] and
            set(files)==set(body['artifacts']) and 'raw.json' in worker['artifacts'] and
            set(worker['artifacts'])==set(worker['sha256']),'host manifest mismatch')
    verify_declared(worker,files)
    require(canonical(ev['reported'])==canonical(worker['evidence']),'worker evidence changed')
    for k in worker.keys()-{'evidence','artifacts','status','commands'}:
        require(k in body and canonical(worker[k])==canonical(body[k]),'worker result changed '+k)


def staged_intake(prior,current,base,identity):
    """Retain both invocations. Only the directory spelling in a CLI call may differ.

    This check is lexical. It never opens a path from a previously written command.
    Distinct worktrees, interpreter flags, sources, hosts and decisions remain conflicts.
    """
    reason='conflict with prior staged intake'
    require(isinstance(prior,dict),reason)
    if canonical(prior)==canonical(current):
        return
    before=prior.get('commands')
    after=current['commands']
    require(isinstance(before,list) and len(before)==len(after)==1 and isinstance(before[0],dict),reason)
    cmd=before[0]
    args=cmd.get('argv')
    new=after[0]['argv']
    require(isinstance(args,list) and all(isinstance(x,str) for x in args) and
            len(args)==len(new) and len(args)>=9 and args[-8:-5]==['-m','src.mission','collect'] and
            args[-4:]==list(identity) and args[:-5]==new[:-5] and args[-4:]==new[-4:],reason)
    for command in (cmd,after[0]):
        cwd=command.get('cwd')
        require(isinstance(cwd,str) and Path(cwd).is_absolute(),reason)
        home=Path(os.path.normpath(Path(cwd)/command['argv'][-5]))
        require(home==base,reason)
    expected=dict(current,commands=[dict(after[0],argv=args,cwd=cmd['cwd'])])
    require(canonical(prior)==canonical(expected),reason)


def collect(h,task,instance,host,reason):
    require(isinstance(host,str) and host.strip() and reason.strip(),'missing observed host or disposition')
    a,t=h._active(task,instance)
    require(t['kind']==KIND and t['executor']==EXECUTOR,'not a host review')
    with h.tx():
        guard(h)
    folder=h.output_directory(t)
    submission=checked(folder,'host_result.json')
    signature=digest(submission)
    d=read_numeric(submission)
    status=validate_delivery(t,d)
    require(status in ('done','failed') and d.get('job')==t['job'],'job or outcome mismatch')
    require('raw.json' in d['artifacts'] and not {'delivery.json','host_result.json'}.intersection(
             k.casefold() for k in d['artifacts']),'missing raw or reserved artifact')
    declared=d.get('sha256')
    require(isinstance(declared,dict) and set(declared)==set(d['artifacts']),'incomplete worker checksums')
    files={name:digest(checked(folder,name)) for name in d['artifacts']}
    verify_declared(d,files)
    require(canonical(read_numeric(folder/'raw.json'))==canonical(d['values']),'raw content differs')
    require(digest(submission)==signature,'worker submission changed during receipt')
    body=dict(d,artifacts=['host_result.json',*d['artifacts']],status=status)
    body['evidence']=dict(inputs=t['inputs'],raw_sha256=files['raw.json'],host=host,dispatch='native via current session',
       host_result=signature,reported=d['evidence'],started=t['created'],decision=reason,
       source={p:digest(Path(__file__).with_name(p)) for p in
               ('mission.py','dispatch.py','host.py','ledger.py','hatchery.py','renewal.py')})
    body['commands']=[dict(argv=[sys.executable,*sys.orig_argv[1:]],cwd=str(Path.cwd()),exit_code=0,
                      scope='host result import checks only; worker commands and exit codes in host_result.json')]
    path=folder/'delivery.json'
    retry=None
    if not path.exists():
        write(path,body)
    else:
        earlier=read_numeric(checked(folder,'delivery.json'))
        staged_intake(earlier,body,h.base,(task,instance,host,reason))
        retry=dict(command=body['commands'][0],staged_sha256=digest(path),
                   spelling_changed=earlier['commands']!=body['commands'])
        body=earlier
    def seal(ticket,delivery,manifest):
        guard(h)
        require(canonical(delivery)==canonical(body),'staged result changed during collection')
        verify_import(ticket,d,delivery,manifest)
    return h.submit(task,instance,validate=seal,intake_retry=retry)


def overview(h):
    s=h.snapshot()
    report=[]
    for a in s['attempts']:
        if a['executor']!=EXECUTOR:
            continue
        info=dict(task=a['task'],attempt=a['seq'],job=a['job'],instance=a['instance'],started=a['started'],
                  ended=a['ended'],status=a['status'],obsolete=bool(a['obsolete']),ticket=a['ticket'])
        ticket=h._verify(a['ticket'],a['ticket_hash'])
        decision=ticket.get('decision')
        if decision:
            info['decision_at_issue']=decision
        else:
            # Keep pre-policy receipts visible without certifying their premise.
            old=renewal.citations(s,a['task'])
            altered=renewal.changes(old,ticket['inputs'])
            if altered:
                info['unreviewed_citation_changes']=altered
            extra=renewal.additional(s,a['task'],old,ticket['inputs'])
            if extra:
                info['unreviewed_input_changes']=extra
        if a['artifact']:
            d=h._verify(a['artifact'],a['digest'])['delivery']
            info.update(host=d['evidence']['host'],decision=d['evidence']['decision'],receipt=a['artifact'])
        report.append(info)
    retried={(e['task'],e['detail']['attempt']):e['detail']['intake_retry'] for e in s['events']
             if e['kind'] in ('done','failed') and 'intake_retry' in e['detail']}
    for item in report:
        key=item['task'],item['attempt']
        if key in retried:
            item['resumed_intake']=retried[key]
    errors=checks(h,s)
    receipts={a['task']:dict(attempt=a['seq'],path=a['artifact'],sha256=a['digest'])
              for a in s['attempts'] if not a['obsolete'] and a['artifact']}
    return dict(paper=s['paper'],run=s['run'],claim=s['claim'],tasks=s['status'],handoffs=report,
                inputs={} if errors else s['inputs'],term_alerts=[] if errors else renewal.term_alerts(s),
                receipts={} if errors else receipts,renewals={} if errors else renewal.proposals(s),errors=errors)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    actions=parser.add_subparsers(dest='action',required=True)
    q=actions.add_parser('init')
    q.add_argument('request')
    q.add_argument('--root',default='runs')
    q.add_argument('--run')
    for cmd,args in dict(add=['base','request'],issue=['base','task'],collect=['base','task','instance','host','reason'],
                          brief=['base','task','instance','destination'],
                          list=['base']).items():
        q=actions.add_parser(cmd)
        for key in args:
            q.add_argument(key)
        if cmd=='issue':
            q.add_argument('--seconds',type=int,default=900)
            q.add_argument('--renew',help='decision on a changed citation, from list.renewals[TASK]')
    a=parser.parse_args()
    if a.action=='init':
        print(create(a.root,read_numeric(a.request),a.run))
        return 0
    with Hatchery(a.base) as h:
        if a.action=='add':
            add(h,read_numeric(a.request))
        elif a.action=='issue':
            print(json.dumps(issue(h,a.task,a.seconds,renew=read_numeric(a.renew) if a.renew else None),ensure_ascii=False))
            return 0
        elif a.action=='brief':
            from .brief import export
            print(json.dumps(export(h,a.task,a.instance,a.destination),ensure_ascii=False))
            return 0
        elif a.action=='collect':
            print(collect(h,a.task,a.instance,a.host,a.reason))
        state=overview(h)
        print(json.dumps(state,ensure_ascii=False,indent=2))
        return int(bool(state['errors']))


if __name__=='__main__':
    try:
        raise SystemExit(main())
    except (ValueError,OSError,KeyError,TypeError) as err:
        print(type(err).__name__,err,file=sys.stderr)
        raise SystemExit(2)
