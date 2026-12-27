"""Receive a local, operator-dispatched host task and seal its lineage.

The CLI does not create native agents. External host IDs come from the host.
Never dispatch or execute commands contained in a receipt.
"""
import argparse
import json
from pathlib import Path, PureWindowsPath
from .dispatch import identifier, now, read, write, digest, parse_numeric, read_numeric

FIELDS = 'artifacts evidence method values units gaps anomalies assumptions hypothesis next commands'.split()
NO_STATUS=(None,'未知','unknown','unknown (UI, no process status)','unknown (tool, no process status)')


def checked(root, name):
    if not isinstance(name, str) or not name or ':' in name or '\\' in name:
        raise ValueError('expected relative POSIX file name')
    path = Path(name)
    if path.is_absolute() or any(s in ('', '.', '..') or s.endswith((' ','.')) or
                                 PureWindowsPath(s).is_reserved() for s in name.split('/')):
        raise ValueError('unsafe file name')
    root = Path(root).resolve(strict=True)
    target = root / path
    if target.resolve(strict=True)!=target or not target.is_file():
        raise ValueError('out of scope')
    return target


def validate_delivery(t,data):
    if not isinstance(data,dict) or type(data.get('attempt')) is not int:
        raise ValueError('missing or invalid attempt')
    for k in ('paper','run','claim','task','instance','attempt'):
        if data.get(k)!=t[k]:
            raise ValueError('wrong host delivery '+k)
    if not all(k in data for k in FIELDS):
        raise ValueError('incomplete delivery: '+str(set(FIELDS)-data.keys()))
    status={'complete':'done','completed':'done','done':'done','failed':'failed',
            'blocked':'blocked','interrupted':'interrupted'}.get(data.get('status'))
    if not status:
        raise ValueError('missing or invalid status')
    commands=data['commands']
    if not isinstance(commands,list) or (status=='done' and not commands):
        raise ValueError('expected command records')
    for cmd in commands:
        argv=cmd.get('argv') if isinstance(cmd,dict) else None
        structured=(isinstance(argv,list) and bool(argv) and all(isinstance(x,str) for x in argv)
                    and bool(argv[0].strip()))
        if (not isinstance(cmd,dict) or 'exit_code' not in cmd or
            not (cmd.get('command') or cmd.get('cmd') or structured) or
            (type(cmd['exit_code']) is not int and cmd['exit_code'] not in NO_STATUS)):
            raise ValueError('command and exit status required')
    files=data['artifacts']
    if (not isinstance(files,list) or not all(isinstance(f,str) for f in files) or
            len({x.casefold() for x in files})!=len(files)):
        raise ValueError('invalid artifact list')
    json.dumps(data,allow_nan=False)
    return status


def verify_receipt(unit):
    """Check sealed evidence. A reviewed command addendum may only append invocation records."""
    unit=Path(unit)
    receipt=read(checked(unit,'receipt.json'))
    issued=checked(unit,'ticket.json')
    ticket=read(issued)
    if (receipt['task']!=unit.name or receipt['instance']!=ticket['instance'] or
        receipt['ticket_sha256']!=digest(issued)):
        raise ValueError('receipt not traceable to ticket')
    if (any(receipt[k]!=ticket[k] for k in ('task','attempt','paper','claim','run') if k in receipt)
            or ticket['paper']!=unit.parent.parent.name or ticket['run']!=unit.parent.name
            or 'delivery.json' not in receipt['files']):
        raise ValueError('receipt scope mismatch')
    if 'accepted' in receipt:
        sha=receipt['files']['delivery.json']
        if (receipt['accepted']!='accepted/delivery-'+sha+'.json'
                or digest(checked(unit,receipt['accepted']))!=sha):
            raise ValueError('stored delivery snapshot mismatch')
    for name,expected in receipt['files'].items():
        path=checked(unit,'out/'+name)
        if name!='delivery.json' or not (unit/'command_appendix.json').exists():
            if digest(path)!=expected:
                raise ValueError('dependency changed: '+name)
            continue
        appendix=read(checked(unit,'command_appendix.json'))
        original=checked(unit,'accepted/version1.json')
        if (digest(original)!=expected or digest(path)!=appendix['new_sha256'] or
            appendix['original_sha256']!=expected or appendix['receipt']!=digest(unit/'receipt.json')):
            raise ValueError('unverified addendum')
        before=read(original)
        after=read(path)
        additions=appendix['commands']
        if not additions or validate_delivery(ticket,before)!=validate_delivery(ticket,after):
            raise ValueError('invalid addendum')
        allowed=dict(before,commands=before['commands']+additions)
        if json.dumps(allowed,sort_keys=True)!=json.dumps(after,sort_keys=True):
            raise ValueError('only appended commands are permitted')
    return receipt


def verify_declared(data,hashes):
    if set(data['artifacts'])-hashes.keys():
        raise ValueError('missing registered artifacts')
    declared=data.get('sha256')
    if isinstance(declared,dict):
        for name,sha in declared.items():
            if not isinstance(sha,str) or hashes.get(name)!=sha.lower():
                raise ValueError('artifact differs from worker manifest: '+name)


def receive(base, task, host, started, reason, extra=()):
    base = Path(base)
    unit = base/identifier(task)
    t = read_numeric(checked(base,task+'/ticket.json'))
    out = unit/'out'
    if (t['task'] != task or t['paper'] != base.parent.name or t['run'] != base.name
            or Path(t['write_scope']).resolve() != out.resolve()
            or not out.resolve().is_relative_to(base.resolve())):
        raise ValueError('foreign task')
    for dep in t['depends']:
        checked(base,identifier(dep)+'/receipt.json')
        receipt=verify_receipt(base/dep)
        if receipt['status']!='done' or receipt['task']!=dep:
            raise ValueError('invalid prerequisite')
    for item in t['inputs']:
        if digest(checked('.',item['path'])) != item['sha256']:
            raise ValueError('input changed')
    body=checked(out,'delivery.json').read_bytes()
    data=parse_numeric(body.decode('utf-8-sig'))
    status=validate_delivery(t,data)
    if not host or not reason.strip():
        raise ValueError('host identity and integration decision required')
    names = list(dict.fromkeys(['delivery.json', *data['artifacts'], *extra]))
    record = dict(host=host, dispatch='native, via current session', started=started, collected=now(),
                  task=task, instance=t['instance'], attempt=t['attempt'], status=status,
                  paper=t['paper'],run=t['run'],claim=t['claim'],reported_status=data['status'],
                  ticket_sha256=digest(unit/'ticket.json'), reason=reason,
                  files={s:digest(checked(out,s)) for s in names})
    verify_declared(data,record['files'])
    if checked(out,'delivery.json').read_bytes()!=body:
        raise ValueError('delivery changed during collection')
    if (unit/'receipt.json').exists():
        raise FileExistsError('receipt already registered')
    archived=unit/'accepted'
    archived.mkdir(exist_ok=True)
    if archived.resolve()!=unit.resolve()/'accepted':
        raise ValueError('unexpected archive path')
    snapshot=archived/('delivery-'+record['files']['delivery.json']+'.json')
    if not snapshot.exists():
        with snapshot.open('xb') as f:
            f.write(body)
    if digest(checked(archived,snapshot.name))!=record['files']['delivery.json']:
        raise ValueError('delivery snapshot mismatch')
    record['accepted']='accepted/'+snapshot.name
    write(unit/'receipt.json',record)
    return record


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ['base','task','host','started','reason']:
        p.add_argument(name)
    p.add_argument('extra',nargs='*')
    args=p.parse_args()
    print(json.dumps(receive(**vars(args)),ensure_ascii=False))
