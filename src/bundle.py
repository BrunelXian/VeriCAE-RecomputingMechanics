"""Offline snapshots. Archive names are relative and the manifest covers every payload."""
import hashlib
import json
import re
import zipfile
from pathlib import Path, PureWindowsPath
from .dispatch import digest, now, read
from .host import checked
from .ledger import replay
from .hatchery import Hatchery,canonical

ROOT=Path(__file__).resolve().parents[1]
MANIFEST='SHA256SUMS.txt'
ALLOWED={'.py','.json','.md','.cmd','.csv','.html','.txt','.sqlite','.pdf','.svg','.css','.js','.png','.tsv',
         '.jsonl','.log','.dat','.sha256'}


def _name(name):
    p=PureWindowsPath(name)
    if (not name or p.anchor or '\\' in name or ':' in name or
        any(x in ('','.','..') or x.endswith((' ','.')) or x.startswith('.') or
            PureWindowsPath(x).is_reserved() or re.search(r'[<>|?*"\x00-\x1f]',x) for x in name.split('/'))):
        raise ValueError('unsafe member '+repr(name))
    if name.casefold()=='local_review.json':
        raise ValueError('full study archives require the original review tools')
    if p.suffix.lower() not in ALLOWED:
        raise ValueError('unapproved extension '+name)
    return name


def files_under(folder):
    root=Path(folder).resolve(strict=True)
    for item in sorted(root.rglob('*')):
        if item.is_symlink() or not item.resolve().is_relative_to(root):
            raise ValueError('linked resource '+str(item))
        if not item.is_file() or '__pycache__' in item.parts:
            continue
        if item.name.endswith(('-journal','-wal','-shm')):
            raise ValueError('active database, close before exporting')
        if item.suffix.lower() in ALLOWED:
            yield item


def _safe_content(name,body):
    # Local field references and flags are not secrets. Reject credential-bearing payloads.
    if re.search(rb'-----BEGIN [A-Z ]*PRIVATE KEY-----|(?:AKIA|ASIA)[0-9A-Z]{16}|gh[pors]_[A-Za-z0-9]{30,}|sk-(?:proj-)?[A-Za-z0-9_-]{32,}',body):
        raise ValueError('possible credential in '+name)
    if name.lower().endswith('.pdf') and hashlib.sha256(body).hexdigest()!=json.loads((ROOT/'inputs/P01.json').read_text(encoding='utf8'))['sha256']:
        raise ValueError('source PDF not cleared for this archive')


def pack(destination,sources):
    dest=Path(destination)
    dest.parent.mkdir(parents=True,exist_ok=True)
    seen={MANIFEST.lower()}
    lines=[]
    with zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,item in sorted(sources.items()):
            _name(name)
            if name.lower() in seen:
                raise ValueError('duplicate '+name)
            if isinstance(item,Path):
                if item.is_symlink():
                    raise ValueError('linked file')
                body=item.read_bytes()
            else:
                body=item.encode('utf8') if isinstance(item,str) else item
            _safe_content(name,body)
            seen.add(name.lower())
            lines.append(hashlib.sha256(body).hexdigest()+'  '+name)
            z.writestr(name,body)
        z.writestr(MANIFEST,'\n'.join(lines)+'\n')
    return audit(dest)


def audit(path):
    with zipfile.ZipFile(path) as z:
        names=[_name(m.filename) for m in z.infolist()]
        if len(set(s.casefold() for s in names))!=len(names) or MANIFEST not in names:
            raise ValueError('duplicate member or missing manifest')
        if sum(m.file_size for m in z.infolist())>512*1024**2:
            raise ValueError('outside local review size budget')
        manifest=z.read(MANIFEST).decode('utf8').splitlines()
        checks={}
        for line in manifest:
            sha,sep,n=line.partition('  ')
            if not sep or not re.fullmatch('[a-f0-9]{64}',sha) or n in checks:
                raise ValueError('malformed manifest')
            checks[n]=sha
        if not checks or set(checks)!=set(names)-{MANIFEST}:
            raise ValueError('manifest coverage mismatch')
        for name,sha in checks.items():
            data=z.read(name)
            if hashlib.sha256(data).hexdigest()!=sha:
                raise ValueError('digest mismatch '+name)
            _safe_content(name,data)
        source_summary={}
        if 'TASK_BRIEF.json' in checks:
            from .brief import inspect_brief
            source_summary['brief']=inspect_brief(checks,lambda p:json.loads(z.read(p)))
        if 'RUN_INDEX.json' in checks:
            state=json.loads(z.read('RUN_INDEX.json'))
            check_evidence(state,checks,lambda key:json.loads(z.read(key)))
            prefix='runs/'+state['paper']+'/'+state['run']+'/'
            # Preserve the ability to transfer a failed experiment. Report physical
            # conflicts separately from the integrity of this archive.
            from .recheck import evaluate
            hist=evaluate(state,lambda rel:json.loads(z.read(prefix+rel)))
            source_summary['measurements']={k:hist[k] for k in ('scope','interpretation','counts','problems')}
            if 'RUN_SCOPE.json' not in checks:
                raise ValueError('missing committed evidence inventory')
            info=json.loads(z.read('RUN_SCOPE.json'))
            needed,_=registered_paths(state,lambda rel:json.loads(z.read(prefix+rel)))
            if (sorted(needed)!=info['included'] or
                    {n for n in checks if n.startswith('runs/')}!={prefix+p for p in needed} or
                    any(obj['path'] in needed for obj in info['excluded'])):
                raise ValueError('archive run files differ from committed evidence')
            if canonical(Hatchery.inspect_image(z.read(prefix+'state.sqlite')))!=canonical(state):
                raise ValueError('database and index disagree')
            if info.get('source_registry') or 'RUN_SOURCES.json' in checks:
                if info.get('source_registry')!='RUN_SOURCES.json' or 'RUN_SOURCES.json' not in checks:
                    raise ValueError('missing source registry')
                expected=source_registry(state,lambda rel:json.loads(z.read(prefix+rel)),checks)
                if canonical(expected)!=canonical(json.loads(z.read('RUN_SOURCES.json'))):
                    raise ValueError('source registry does not match submitted hashes and archived bytes')
                source_summary['sources']=expected['summary']
            else:
                source_summary['sources']='legacy archive, historical solver bytes not checked'
        return dict(archive=Path(path).name,sha256=digest(path),checked=len(checks),**source_summary,
                    bytes=Path(path).stat().st_size,uncompressed=sum(m.file_size for m in z.infolist()),
                    verified=now())


def foundation():
    paths=[ROOT/'RUN_DEMO.cmd',ROOT/'README.md']
    for folder in ('src','tests','inputs'):
        paths.extend(files_under(ROOT/folder))
    return {f.relative_to(ROOT).as_posix():f for f in paths}


def check_evidence(state,hashes,load,*,container=''):
    """A correct list of hashes alone need not cover the study it describes."""
    prefix=(container or 'runs/')+state['paper']+'/'+state['run']+'/'
    def require(rel,expected=None):
        name=_name(prefix+rel)
        if name not in hashes or expected is not None and hashes[name]!=expected:
            raise ValueError('registered evidence missing or changed: '+name)
        return name
    require('state.sqlite')
    replay(state,lambda rel:load(require(rel)))
    for event in state['events']:
        if event['kind']=='input':
            require(event['detail']['path'],event['detail']['sha256'])
    for r in state['inputs'].values():
        require(r['path'],r['sha256'])
    for a in state['attempts']:
        ticket=load(require(a['ticket'],a['ticket_hash']))
        for ref in ticket['inputs']:
            require(ref['path'],ref['sha256'])
        if a['artifact']:
            rec=load(require(a['artifact'],a['digest']))
            original=load(require(rec['source']))
            if json.dumps(original,sort_keys=True)!=json.dumps(rec['delivery'],sort_keys=True):
                raise ValueError('archived source differs from official record')
            for item,sha in rec['artifact_hashes'].items():
                require(ticket['write_scope']+'/'+item,sha)
            if ticket.get('receipt_check')=='field_v1':
                from .field_intake import verify_archive
                verify_archive(ticket,rec,lambda rel:load(require(rel)))


def registered_paths(state,load):
    """Derive the record set only from committed transitions and registered receipts."""
    include={'state.sqlite'}
    staged=set()
    for event in state['events']:
        if event['kind']=='input':
            include.add(event['detail']['path'])
    for r in state['inputs'].values():
        include.add(r['path'])
    for a in state['attempts']:
        include.add(a['ticket'])
        ticket=load(a['ticket'])
        include.update(i['path'] for i in ticket['inputs'])
        if a['artifact']:
            include.add(a['artifact'])
            rec=load(a['artifact'])
            include.add(rec['source'])
            include.update(ticket['write_scope']+'/'+name for name in rec['artifact_hashes'])
            if ticket.get('receipt_check')=='field_v1':
                from .field_intake import producer_paths
                include.update(producer_paths(ticket))
        else:
            staged.add(ticket['write_scope'])
    return include,staged


def inventory(h,state):
    include,staged=registered_paths(state,lambda rel:read(checked(h.base,rel)))
    excluded=[]
    for item in sorted(h.base.rglob('*')):
        if item.is_symlink() or item.resolve()!=item.absolute():
            raise ValueError('linked resource '+str(item))
        rel=item.relative_to(h.base).as_posix()
        if not item.is_file() or rel in include:
            continue
        top=rel.split('/')[0]
        if rel in ('state.sqlite-journal','state.sqlite-wal','state.sqlite-shm'):
            excluded.append(dict(path=rel,role='sqlite-sidecar'))
            continue
        role=('staged' if any(rel.startswith(d+'/') for d in staged) else
              'unregistered' if top in ('inputs','tasks','results') else 'supplement')
        excluded.append(dict(path=rel,role=role,bytes=item.stat().st_size,sha256=digest(item)))
    return dict(policy='committed records only, excluded originals stay in the run directory',
                included=sorted(include),excluded=excluded)


def source_registry(state,load,checks):
    """Link each declared Python digest with matching code, including failed and superseded attempts."""
    files={}
    for key in sorted(checks):
        if key.endswith('.py') and key.startswith(('src/','local/versions/')):
            files[checks[key]]=key
    sources={}
    undeclared=[]
    for a in state['attempts']:
        if not a['artifact']:
            continue
        rec=load(a['artifact'])
        value=rec['delivery']['evidence'].get('source')
        if isinstance(value,str):
            value={'unknown.py':value}
        found=False
        if isinstance(value,dict):
            for label,sha in value.items():
                if not (label.endswith('.py') and isinstance(sha,str) and re.fullmatch('[a-f0-9]{64}',sha)):
                    continue
                info=sources.setdefault(sha,dict(path=files.get(sha),labels=[],count=0))
                if label not in info['labels']:
                    info['labels'].append(label)
                info['count']+=1
                found=True
        if not found:
            undeclared.append(a['artifact'])
    return dict(format=1,scope='Declared Python digests only. Archived old versions are evidence, never auto-loaded.',
                versions=sources,undeclared=undeclared,
                summary=dict(references=sum(v['count'] for v in sources.values()),versions=len(sources),
                             missing=sum(v['path'] is None for v in sources.values()),undeclared=len(undeclared)))


def attach_sources(payload,state,load):
    # Only obtain old bytes from the local curated archive, never from an input filename.
    checks={}
    for key,item in list(payload.items()):
        if key.startswith('src/') and key.endswith('.py'):
            blob=item.read_bytes()
            payload[key]=blob
            checks[key]=hashlib.sha256(blob).hexdigest()
    need=set(source_registry(state,load,checks)['versions'])-set(checks.values())
    if need:
        base=ROOT/'local/versions'
        for path in sorted(base.rglob('*.py')):
            if path.resolve()!=path.absolute() or path.is_symlink():
                continue
            blob=path.read_bytes()
            sha=hashlib.sha256(blob).hexdigest()
            if sha not in need:
                continue
            name='local/versions/'+sha+'.py'
            payload[name]=blob
            checks[name]=sha
            need.remove(sha)
            if not need:
                break
    return source_registry(state,load,checks)


def export(base,destination):
    base=Path(base).resolve(strict=True)
    if Path(destination).resolve().is_relative_to(base):
        raise ValueError('destination must be outside run')
    payload=foundation()
    with Hatchery(base) as h,h.tx():
        state=h._snapshot()
        if 'running' in state['status'].values() or h.verify(state):
            raise ValueError('close active attempts and check integrity before export')
        prefix=Path('runs')/state['paper']/state['run']
        hashes={}
        info=inventory(h,state)
        if h.db.execute('PRAGMA quick_check').fetchone()[0]!='ok':
            raise ValueError('unexpected SQLite integrity error')
        for rel in info['included']:
            name=_name((prefix/rel).as_posix())
            # Capture SQLite's own consistent image under the writer lock. A cold
            # rollback journal can remain after a test worker exited before commit.
            payload[name]=h.db.serialize() if rel=='state.sqlite' else checked(base,rel).read_bytes()
            hashes[name]=hashlib.sha256(payload[name]).hexdigest()
        check_evidence(state,hashes,lambda key:json.loads(payload[key]))
        info['source_registry']='RUN_SOURCES.json'
        sources=attach_sources(payload,state,lambda rel:json.loads(payload[(prefix/rel).as_posix()]))
        payload['RUN_SOURCES.json']=json.dumps(sources,ensure_ascii=False,indent=2)
        payload['RUN_INDEX.json']=json.dumps(state,ensure_ascii=False,indent=2)
        payload['RUN_SCOPE.json']=json.dumps(info,ensure_ascii=False,indent=2)
    return pack(destination,payload)
