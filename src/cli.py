"""Local operator interface. All filenames within a run are relative to its root."""
import argparse
import json
from pathlib import Path
import sys
from .dispatch import read,read_numeric
from .hatchery import Hatchery
from . import units
from .assessment import evaluate as assessment
from .study import work,work_ready,react,reconcile,seal,claim_task,validate_roles,submit_external
from .demo import start,run_demo
from .interruption import demonstrate


def print_record(r):
    print(json.dumps(r,ensure_ascii=False,indent=2,allow_nan=False))


def parser():
    p=argparse.ArgumentParser(prog='python -m src.cli')
    actions=p.add_subparsers(dest='action',required=True)
    for action in ['demo','crash','import']:
        q=actions.add_parser(action)
        q.add_argument('--root',default='runs')
        if action=='demo':
            q.add_argument('--no-crash',action='store_true')
        if action=='import':
            q.add_argument('mode',choices=['beam','heat','spectrum'])
            q.add_argument('case')
            q.add_argument('--model')
            q.add_argument('--run')
    for action,fields in dict(status=[],assess=[],history=[],plan=['specs','reason'],claim=['task'],submit=['task','instance'],
            execute=['ticket'],run=[],retry=['task','reason'],recover=[],verify=[],snapshot=[],inventory=[],
            revise=['name','data','reason'],result=['task'],ticket=['task']).items():
        q=actions.add_parser(action)
        q.add_argument('base')
        for k in fields:
            q.add_argument(k)
        if action=='claim':
            q.add_argument('--seconds',type=int,default=600)
            q.add_argument('--executor',default='operator')
        if action=='recover':
            q.add_argument('--confirmed-dead',help='exact instance after confirming worker exit')
            q.add_argument('--reason',help='observed reason for the specific confirmed exit')
    for action in ['export','audit-bundle']:
        q=actions.add_parser(action)
        q.add_argument('path')
        if action=='export':
            q.add_argument('destination')
    return p


def main(args=None):
    a=parser().parse_args(args)
    op=a.action
    if op=='demo':
        return 0 if run_demo(a.root,not a.no_crash)[1]['workflow_ok'] else 1
    if op=='crash':
        print(demonstrate(a.root,read(Path(__file__).resolve().parents[1]/'inputs/B01.json')))
        return 0
    if op in ('export','audit-bundle'):
        from .bundle import export,audit
        print_record(export(a.path,a.destination) if op=='export' else audit(a.path))
        return 0
    if op=='import':
        model=None
        if a.model is not None:
            model=read_numeric(a.model)
            if not isinstance(model,dict):
                raise ValueError('explicit model must be a JSON object')
        with start(a.root,read_numeric(a.case),a.mode,a.run,model) as h:
            print(h.base)
        return 0
    with Hatchery(a.base) as h:
        if op=='status':
            print_record(h.snapshot())
        elif op=='history':
            from .recheck import queue
            state=h.snapshot()
            errors=h.verify(state)
            if errors:
                raise ValueError(str(errors))
            audit=queue(h,state)
            print_record(audit)
            if audit['problems']:
                return 1
            return 0 if audit['counts'].get('consistent',0) else 2
        elif op=='assess':
            state=h.snapshot()
            errors=h.verify(state)
            if errors:
                raise ValueError(str(errors))
            verdict=assessment(h,state)
            if verdict is None:
                raise ValueError('assess supports the beam and heat benchmarks only')
            print_record(verdict)
            return 0 if verdict['verified_against_protocol'] else 1
        elif op=='inventory':
            from .bundle import inventory
            with h.tx():
                print_record(inventory(h,h._snapshot()))
        elif op=='plan':
            steps=read_numeric(a.specs)
            if any(s['kind']=='native_review' for s in steps):
                raise ValueError('use src.mission init or add for a host task')
            h.plan(steps,a.reason,validate=validate_roles)
        elif op=='claim':
            if h._specs().get(a.task,{}).get('kind')=='native_review' or a.executor=='session_handoff':
                raise ValueError('use src.mission issue for a host task')
            print_record(claim_task(h,a.task,a.executor,a.seconds))
        elif op=='submit':
            if h._specs().get(a.task,{}).get('kind')=='native_review':
                raise ValueError('use src.mission collect for a host task')
            print(submit_external(h,a.task,a.instance))
        elif op=='ticket':
            current=[v for v in h.snapshot()['attempts'] if v['task']==a.task and not v['obsolete']]
            if not current:
                raise ValueError('no attempt')
            print_record(h._verify(current[-1]['ticket'],current[-1]['ticket_hash']))
        elif op=='execute':
            print(work(h,read_numeric(a.ticket)))
        elif op=='result':
            print_record(h.result(a.task))
        elif op=='run':
            work_ready(h)
            if h.snapshot()['tasks'].get('compare',{}).get('kind')=='contrast':
                react(h)
                work_ready(h)
                reconcile(h)
            state=h.snapshot()
            statuses=state['status'].copy()
            verdict=assessment(h,state)
            if verdict is not None:
                statuses['_assessment']=verdict
            print_record(statuses)
        elif op=='retry':
            h.retry(a.task,a.reason)
        elif op=='revise':
            if a.name not in h.snapshot()['inputs']:
                raise ValueError('unknown input to revise')
            data=read_numeric(a.data)
            units.revision(h,a.name,data)
            print_record(h.put(a.name,data,a.reason))
        elif op=='recover':
            print_record(h.recover(a.confirmed_dead,reason=a.reason))
        elif op=='verify':
            errors=h.verify()+units.audit(h)
            try:
                validate_roles(h.snapshot()['tasks'])
            except ValueError as exc:
                errors.append(str(exc))
            report=dict(errors=errors)
            if not errors:
                verdict=assessment(h)
                if verdict is not None:
                    report['assessment']=verdict
                    errors.extend(verdict['field_review']['problems'])
            print_record(report)
            return 1 if errors else 0
        elif op=='snapshot':
            print(seal(h))
    return 0


if __name__=='__main__':
    try:
        raise SystemExit(main())
    except (ValueError,KeyError,ArithmeticError,OSError,TypeError,IndexError) as exc:
        print(type(exc).__name__,exc,file=sys.stderr)
        raise SystemExit(2)
