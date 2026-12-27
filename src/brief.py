"""Minimal, read-only file bundle for a single active native assignment.

An operator transmits this bundle, observes who received it, and authenticates
the reply separately. It carries only a ticket and its explicit JSON inputs.
There is no application code, queue, transcript or ambient project directory.
"""
import hashlib
import json
from pathlib import Path
from .dispatch import now
from .host import checked
from .ledger import require

HEADER='TASK_BRIEF.json'
IDENTITY=('paper','claim','run','task','attempt','instance','job')


def describe(ticket,sha):
    return dict(version=1,identity={k:ticket[k] for k in IDENTITY},
            ticket=ticket['ticket_path'],sha256=sha,output=ticket['write_scope'],
            expires=ticket['budget']['expires'],count=len(ticket['inputs']),
            scope='仅此工单及其直接 JSON 输入。依赖收据为完整 JSON，可能包含上游所列的证据、命令与路径。',
            instructions='只读本包。依据工单向宿主指定的写目录提交文件，不运行包内命令，不操作队列。')


def inspect_brief(checks,load):
    """Check exact coverage, including the absence of unassigned files."""
    from .mission import KIND,EXECUTOR
    header=load(HEADER)
    name=header['ticket']
    t=load(name)
    require(t['kind']==KIND and t['executor']==EXECUTOR and t['delegation'] is False,'not a native handoff')
    require(name==t['ticket_path'] and name.endswith('/ticket.json') and
            name[:-len('ticket.json')]+'out'==t['write_scope'],'misplaced ticket')
    require(header==describe(t,checks[name]),'different assignment header')
    expected={name,HEADER}
    for item in t['inputs']:
        p=item['path']
        require(p not in expected and p.endswith('.json') and checks.get(p)==item['sha256'],'input mismatch '+p)
        value=load(p)
        if 'task' in item:
            dep=value['delivery']
            require(all(dep[k]==t[k] for k in ('paper','run','claim')) and dep['task']==item['task']
                    and dep['attempt']==item['version'],'other dependency')
        expected.add(p)
    require(set(checks)==expected,'unassigned file in handoff')
    return dict(**header['identity'],inputs=header['count'],ticket=name,output=header['output'])


def export(h,task,instance,destination):
    from .bundle import pack
    from .mission import guard
    dest=Path(destination).resolve()
    require(not dest.is_relative_to(h.base.resolve()),'destination must be outside run')
    with h.tx():
        guard(h)
        a,t=h._active(task,instance)
        h.resolve(t)
        members={t['ticket_path']:a['ticket_hash']}
        for item in t['inputs']:
            require(item['path'] not in members,'duplicate input')
            members[item['path']]=item['sha256']
        data={name:checked(h.base,name).read_bytes() for name in members}
        checks={p:hashlib.sha256(b).hexdigest() for p,b in data.items()}
        require(checks==members,'brief changed during read')
        data[HEADER]=json.dumps(describe(t,a['ticket_hash']),ensure_ascii=False,indent=2).encode('utf8')
        checks[HEADER]=hashlib.sha256(data[HEADER]).hexdigest()
        inspect_brief(checks,lambda p:json.loads(data[p]))
        require(t['budget']['expires']>now(),'expired before export')
    return pack(dest,data)
