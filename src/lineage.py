"""Read-only walk of append-only native dispatch histories, independent of active host memory."""
from datetime import datetime
from pathlib import Path
from .dispatch import digest,identifier,read
from .host import checked,verify_receipt,validate_delivery,verify_declared
from .ledger import require


def stamp(iso):
    d=datetime.fromisoformat(iso)
    if d.utcoffset() is None:
        raise ValueError('offset required')
    return d


def chain(base):
    base=Path(base)
    names=['initial.json']
    extra={p.name for p in base.glob('amended*.json')}
    while extra:
        name='amended'+(str(len(names)) if len(names)>1 else '')+'.json'
        require(name in extra,'missing amendment '+name)
        extra.remove(name)
        names.append(name)
    tasks={}
    issues={}
    previous=None
    versions=[]
    for name in names:
        path=checked(base,name)
        event=read(path)
        if previous:
            require(event.get('previous',event.get('before'))==previous,'amendment out of sequence '+str(path))
            require(all(event['tasks'].get(k)==v for k,v in tasks.items()),'previous objective changed')
        added=[identifier(k) for k in event['tasks'] if k not in tasks]
        require(added,'empty dispatch')
        tasks.update(event['tasks'])
        issues.update({task:name for task in added})
        previous=digest(path)
        versions.append(dict(path=name,sha256=previous,added=added))
    expected=set(tasks)
    present={p.parent.name for p in base.glob('*/ticket.json')}
    require(present==expected,'dispatch/ticket set differs '+str(expected^present))
    return tasks,issues,versions


def inspect(root,base,allow_pending=False,legacy=()):
    root=Path(root).resolve(strict=True)
    base=Path(base).resolve(strict=True)
    require(base.is_relative_to(root),'unexpected scope')
    tasks,issues,plans=chain(base)
    units=[]
    pending=[]
    receipts={}
    ids=set()
    def unitfile(task,name):
        return checked(base,task+'/'+name)
    for k,objective in tasks.items():
        t=read(unitfile(k,'ticket.json'))
        require(t['paper']==base.parent.name and t['run']==base.name and
                t['task']==k and t['objective']==objective,'ticket scope '+k)
        require(t['instance'] not in ids,'instance reused')
        ids.add(t['instance'])
        require(t['write_scope']==(base/k/'out').relative_to(root).as_posix() and
                t['delegation'] is False,'assignment scope '+k)
        for item in t['inputs']:
            require(digest(checked(root,item['path']))==item['sha256'],'input changed '+item['path'])
        for dep in t['depends']:
            require(dep in receipts and receipts[dep]['status']=='done' and
                  stamp(receipts[dep]['collected'])<=stamp(t['created']),'dependency before hand-off '+k)
        if allow_pending and not (base/k/'receipt.json').exists():
            pending.append(k)
            continue
        unit=base/k
        receipt=verify_receipt(unit)
        receipts[k]=receipt
        data=read(unitfile(k,'out/delivery.json'))
        verify_declared(data,receipt['files'])
        missing='status' not in data
        if missing:
            require((t['run'],k,receipt['files']['delivery.json']) in legacy and
                    'reported_status' not in receipt,'unrecognized historical format')
            # Report this field as absent. Never mutate a historical delivery.
            data={**data,'status':receipt['status']}
        require(validate_delivery(t,data)==receipt['status'],'inconsistent status')
        require(stamp(t['created'])<=stamp(receipt['started'])<=stamp(receipt['collected']),
                'receipt chronology '+k)
        commands=data['commands']
        units.append(dict(paper=t['paper'],run=t['run'],claim=t['claim'],task=k,
            path=unit.relative_to(root).as_posix(),issue=issues[k],inputs=len(t['inputs']),
            host=receipt['host'],created=t['created'],started=receipt['started'],collected=receipt['collected'],
            instance=t['instance'],status=receipt['status'],missing_status=missing,
            addendum=(unit/'command_appendix.json').is_file(),dependencies=t['depends'],
            registered=len(receipt['files']),commands=len(commands),
            nonzero=sum(type(c['exit_code']) is int and c['exit_code']!=0 for c in commands),
            no_exit_code=sum(type(c['exit_code']) is not int for c in commands),
            ticket=digest(unit/'ticket.json'),receipt=digest(unit/'receipt.json')))
    return dict(path=base.relative_to(root).as_posix(),plans=plans,units=units,pending=pending)
