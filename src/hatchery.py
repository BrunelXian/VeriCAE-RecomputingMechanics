"""One durable, single-paper task graph per directory.

SQLite serializes state transitions. Files are evidence, never instructions.
The task id is logical. Each checkout gets a fresh instance, attempt and job.
"""
from contextlib import contextmanager
from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

from .dispatch import now, digest, identifier, read, read_numeric, write, ticket, parse_numeric
from .host import FIELDS, checked


SCHEMA = """
CREATE TABLE meta(paper TEXT, run TEXT, claim TEXT, created TEXT);
CREATE TABLE inputs(name TEXT PRIMARY KEY COLLATE NOCASE, version INTEGER, path TEXT, sha256 TEXT);
CREATE TABLE tasks(id TEXT PRIMARY KEY COLLATE NOCASE, spec TEXT, status TEXT, attempt INTEGER DEFAULT 0);
CREATE TABLE attempts(task TEXT, seq INTEGER, instance TEXT UNIQUE, job TEXT UNIQUE,
    executor TEXT, started TEXT, expires TEXT, ended TEXT, status TEXT, obsolete INTEGER DEFAULT 0,
    ticket TEXT, ticket_hash TEXT, artifact TEXT, digest TEXT, PRIMARY KEY(task,seq));
CREATE TABLE events(id INTEGER PRIMARY KEY, at TEXT, task TEXT, kind TEXT, detail TEXT);
"""


def canonical(v):
    return json.dumps(v, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(',',':'))


def has_values(value):
    """Empty structured worker outputs carry no measurements. Scalar zero does."""
    return value is not None and (not isinstance(value,(dict,list,str)) or bool(value))


def accepts_failure(spec,value):
    return has_values(value) and (spec.get('failure_form')!='mapping' or isinstance(value,dict))


def pending_status(spec,state):
    """Dependency status, before any additional requirements on the delivered values."""
    failed=spec.get('inspect_failed',[])
    pending=[state[d] for d in spec['depends'] if not
             (state[d]=='done' or (state[d]=='failed' and d in failed))]
    if 'skipped' in pending or any(state[d]=='done' for d in spec.get('only_on_failure',[])):
        return 'skipped'
    if any(v in ('failed','blocked','interrupted') for v in pending):
        return 'blocked'
    return 'waiting' if pending else 'ready'


def tighten_guard(spec,dependencies,form,reason,prev):
    if (not dependencies or not reason or prev not in ('waiting','ready','skipped','blocked')
            or spec.get('failure_values') and not (
                spec['failure_values']==dependencies and not spec.get('failure_form') and form=='mapping')):
        raise ValueError('cannot change an in-flight, completed or unrelated guard')
    new={**spec,'failure_values':dependencies}
    if form is not None:
        new['failure_form']=form
    return new


def _safe_folder(base, rel):
    path = base / rel
    if not path.resolve().is_relative_to(base.resolve()) or path.resolve() != path.absolute():
        raise ValueError('directory escapes run')
    return path


def _graph(specs, inputs):
    remaining=set(specs)
    for key,spec in specs.items():
        identifier(key)
        identifier(spec['kind'])
        if not isinstance(spec['objective'],str) or not spec['objective'].strip():
            raise ValueError('objective required')
        for field,available in [('depends',specs),('uses',inputs),('inspect_failed',spec['depends'])]:
            refs=spec.get(field,[])
            if not isinstance(refs,list) or len(set(refs))!=len(refs) or any(x not in available for x in refs):
                raise ValueError('bad or foreign '+field)
        if not set(spec['depends']).isdisjoint(spec['uses']):
            raise ValueError('ambiguous reference to input and dependency')
        guards=spec.get('only_on_failure',[])
        if (not isinstance(guards,list) or len(set(guards))!=len(guards) or
                not set(guards).issubset(spec.get('inspect_failed',[]))):
            raise ValueError('missing failure evidence')
        if spec['kind']=='field_export_v1' or spec.get('receipt_check')=='field_v1':
            if (spec['kind']!='field_export_v1' or spec.get('receipt_check')!='field_v1'
                    or 'field_plan' not in spec['uses']):
                raise ValueError('field export requires a registered plan and field_v1')
        if 'receipt_check' in spec:
            from .receipt_checks import RULES
            if identifier(spec['receipt_check']) not in RULES:
                raise ValueError('unknown receipt rule')
        if 'observed_field' in spec:
            identifier(spec['observed_field'])
            if len(guards)!=1 or guards!=spec['depends'] or spec['uses']:
                raise ValueError('an observation needs a single guarded parent')
        needs=spec.get('failure_values',[])
        if (not isinstance(needs,list) or len(set(needs))!=len(needs) or
                not set(needs).issubset(guards) or
                'failure_form' in spec and (not needs or spec['failure_form']!='mapping')):
            raise ValueError('invalid failure value guard')
    while remaining:
        ready={k for k in remaining if remaining.isdisjoint(specs[k]['depends'])}
        if not ready:
            raise ValueError('cyclic dependencies')
        remaining-=ready


def _descendants(specs, keys):
    closure=set(keys)
    while True:
        new={k for k,x in specs.items() if not closure.isdisjoint(x['depends'])}-closure
        if not new:
            return closure
        closure.update(new)


class Hatchery:
    @classmethod
    def create(cls, root, paper, run, claim):
        identifier(claim)
        root=Path(root).resolve()
        base=_safe_folder(root,Path(identifier(paper))/identifier(run))
        base.mkdir(exist_ok=False, parents=True)
        db=sqlite3.connect(base/'state.sqlite')
        try:
            db.executescript(SCHEMA)
            db.execute('INSERT INTO meta VALUES (?,?,?,?)',(paper,run,claim,now()))
            db.commit()
        finally:
            db.close()
        return cls(base)

    def __init__(self, base):
        self.base=Path(base).resolve(strict=True)
        self.db=sqlite3.connect(checked(self.base,'state.sqlite').as_uri()+'?mode=rw',
                                timeout=10, uri=True,isolation_level=None)
        self.db.row_factory=sqlite3.Row
        self.meta=dict(self.db.execute('SELECT * FROM meta').fetchone())
        if self.meta['paper']!=self.base.parent.name or self.meta['run']!=self.base.name:
            self.close()
            raise ValueError('paper/run directory does not match manifest')

    def __enter__(self):
        return self

    def __exit__(self,*args):
        self.close()

    def close(self):
        self.db.close()

    @contextmanager
    def tx(self):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            yield
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    def _generation(self):
        # data_version changes for writes by other connections. total_changes
        # also covers local SQL outside the queue API, including rolled-back work.
        return self.db.execute('PRAGMA data_version').fetchone()[0],self.db.total_changes

    def _check_ledger(self):
        from .ledger import replay
        replay(self._snapshot())

    @contextmanager
    def _operation(self):
        """Check a restored or externally changed DB under the same lock as use."""
        with self.tx():
            if self._generation()!=getattr(self,'_checked',None):
                self._check_ledger()
            yield
            stamp=self._generation()
        # Only trust our own successful transitions. Never cache file integrity.
        self._checked=stamp

    def _event(self,kind,task=None,**detail):
        self.db.execute('INSERT INTO events(at,task,kind,detail) VALUES(?,?,?,?)',
                        (now(),task,kind,canonical(detail)))

    def _specs(self):
        return {r['id']:json.loads(r['spec']) for r in self.db.execute('SELECT * FROM tasks ORDER BY rowid')}

    def _inputs(self):
        return {r['name']:dict(r) for r in self.db.execute('SELECT * FROM inputs ORDER BY name')}

    def _status(self):
        return {r['id']:r['status'] for r in self.db.execute('SELECT * FROM tasks ORDER BY rowid')}

    def _refresh(self):
        specs=self._specs()
        state=self._status()
        for _ in range(len(specs)+1):
            changed=False
            for k,x in specs.items():
                if state[k] not in ('waiting','ready','blocked','skipped'):
                    continue
                status=pending_status(x,state)
                evidence=[]
                if status=='ready':
                    for d in x.get('failure_values',[]):
                        if not accepts_failure(x,self.result(d)['values']):
                            a=self._load_attempt(d)
                            evidence.append(dict(task=d,attempt=a['seq'],sha256=a['digest']))
                    if evidence:
                        status='skipped'
                if state[k]!=status:
                    self.db.execute('UPDATE tasks SET status=? WHERE id=?',(status,k))
                    detail=dict(previous=state[k])
                    if evidence:
                        detail['missing_values']=evidence
                    self._event(status,k,**detail)
                    state[k]=status
                    changed=True
            if not changed:
                return
        raise RuntimeError('nonconvergent task graph')

    def require_failure_values(self,task,dependencies,reason,*,form=None):
        """Tighten a legacy unclaimed branch once. Preserve its original plan event."""
        with self._operation():
            specs=self._specs()
            spec=specs[task]
            if spec.get('failure_values')==dependencies and spec.get('failure_form')==form:
                return False
            specs[task]=tighten_guard(spec,dependencies,form,reason,self._status()[task])
            _graph(specs,self._inputs())
            self.db.execute('UPDATE tasks SET spec=? WHERE id=?',(canonical(specs[task]),task))
            self._event('failure_guard',task,dependencies=dependencies,form=form,reason=reason)
            self._refresh()
            return True

    def _invalidate(self,specs,keys,reason):
        affected=_descendants(specs,keys)
        for task in sorted(affected):
            self.db.execute("""UPDATE attempts SET obsolete=1,
               status=CASE WHEN status='running' THEN 'interrupted' ELSE status END,
               ended=coalesce(ended,?) WHERE task=? AND obsolete=0""",(now(),task))
            self.db.execute("UPDATE tasks SET status='waiting' WHERE id=?",(task,))
            self._event('invalidated',task,reason=reason)
        return sorted(affected)

    def put(self,name,data,reason='import'):
        identifier(name)
        canonical(data)
        if isinstance(data,dict) and any(data.get(k,self.meta[k])!=self.meta[k] for k in ('paper','run','claim')):
            raise ValueError('foreign input context')
        with self._operation():
            sources=self._inputs()
            old=sources.get(name)
            if old:
                try:
                    if canonical(self._verify(old['path'],old['sha256']))==canonical(data):
                        return []
                except (OSError,ValueError) as exc:
                    self._event('damaged',name=name,previous=old,reason=str(exc))
            if not old and name.lower() in {k.lower() for k in sources}:
                raise ValueError('name collision')
            version=(old['version'] if old else 0)+1
            # Unique file names allow a retry after a crash between filesystem and DB commit.
            rel=f'inputs/{name}/v{version}-{uuid4().hex[:10]}.json'
            path=_safe_folder(self.base,rel)
            write(path,data)
            self.db.execute('INSERT OR REPLACE INTO inputs VALUES (?,?,?,?)',(name,version,rel,digest(path)))
            specs=self._specs()
            changed=self._invalidate(specs,[k for k,x in specs.items() if name in x['uses']],reason)
            self._event('input',name=name,version=version,path=rel,sha256=digest(path),reason=reason,
                        affected=changed,previous=old)
            self._refresh()
            if old:
                self._check_ledger()
            return changed

    def plan(self, specs, reason, cost='one local operation per task', evidence=None, *, validate=None):
        with self._operation():
            current=self._specs()
            new=current.copy()
            for item in specs:
                t={'uses':[],'depends':[],**item}
                key=identifier(t['id'])
                if key.lower() in {k.lower() for k in new}:
                    raise ValueError('duplicate task')
                if any(t.get(k,self.meta[k])!=self.meta[k] for k in ('paper','run','claim')):
                    raise ValueError('foreign task')
                new[key]=t
            _graph(new,self._inputs())
            for key,item in new.items():
                if key in current or 'observed_field' not in item:
                    continue
                dep,=item['depends']
                a=self._load_attempt(dep)
                if a is None or a['status']!='failed':
                    raise ValueError('missing measured failure')
                cause=self.result(dep)['values'][item['observed_field']]
                link=dict(task=dep,attempt=a['seq'],sha256=a['digest'],cause=cause)
                if canonical(link)!=canonical(evidence):
                    raise ValueError('failure evidence differs from active attempt')
            if validate is not None:
                validate(new)
            for key,t in new.items():
                if key not in current:
                    self.db.execute("INSERT INTO tasks(id,spec,status) VALUES(?,?,'waiting')",(key,canonical(t)))
            self._event('plan',before=list(current),after=list(new),reason=reason,cost=cost,
                        evidence=evidence,added=[t for k,t in new.items() if k not in current])
            self._refresh()

    def _load_attempt(self,key):
        return self.db.execute("""SELECT a.* FROM attempts a JOIN tasks t
               ON t.id=a.task AND a.seq=t.attempt WHERE a.task=? AND a.obsolete=0""",(key,)).fetchone()

    def _verify(self,path,expected,*,strict=False):
        p=checked(self.base,path)
        content=p.read_bytes()
        if hashlib.sha256(content).hexdigest()!=expected:
            raise ValueError('digest mismatch: '+path)
        # Read historical bytes as issued. On intake, prevent silent rounding or key loss.
        return parse_numeric(content.decode('utf-8-sig')) if strict else json.loads(content)

    def _verified_delivery(self,a):
        """Read the preserved submission and all attachments, including non-JSON evidence."""
        rec=self._verify(a['artifact'],a['digest'])
        if canonical(read(checked(self.base,rec['source'])))!=canonical(rec['delivery']):
            raise ValueError('delivery changed '+rec['source'])
        folder=self._verify(a['ticket'],a['ticket_hash'])['write_scope']
        for name,sha in rec['artifact_hashes'].items():
            if digest(checked(self.base,folder+'/'+name))!=sha:
                raise ValueError('raw artifact changed '+name)
        if rec.get('receipt_check')=='field_v1':
            from .field_intake import verify
            verify(self,self._verify(a['ticket'],a['ticket_hash']),rec['delivery'])
        return rec['delivery']

    def _refs(self,spec):
        sources=self._inputs()
        items=[sources[i] for i in spec['uses']]
        for dep in spec['depends']:
            a=self._load_attempt(dep)
            if not a or not a['artifact']:
                raise ValueError('no registered output '+dep)
            self._verified_delivery(a)
            items.append(dict(task=dep,version=a['seq'],path=a['artifact'],sha256=a['digest']))
        for ref in items:
            self._verify(ref['path'],ref['sha256'])
        return items

    def claim(self,task=None,executor='deterministic',seconds=120,*,kinds=None,describe=None):
        if not isinstance(seconds,int) or isinstance(seconds,bool) or not 1<=seconds<=86400:
            raise ValueError('invalid lease')
        with self._operation():
            state=self._status()
            specs=self._specs()
            if task is None:
                task=next((k for k,v in state.items() if v=='ready' and
                           (kinds is None or specs[k]['kind'] in kinds)),None)
                if task is None:
                    return None
            if state.get(task)!='ready':
                raise ValueError('task not available')
            spec=specs[task]
            if kinds is not None and spec['kind'] not in kinds:
                raise ValueError('unsupported executor kind')
            refs=self._refs(spec)
            decision=describe(self,task,specs,refs) if describe else None
            if 'observed_field' in spec:
                field=spec['observed_field']
                source=self.result(spec['depends'][0])
                if (not isinstance(decision,dict) or decision.get('basis')!='observed_failure' or
                        decision.get('field')!=field or canonical(decision.get('evidence'))!=canonical(refs) or
                        'observation' not in decision or source['status']!='failed' or
                        canonical(source['values'][field])!=canonical(decision['observation'])):
                    raise ValueError('missing or stale failure decision')
            seq=self.db.execute('SELECT attempt FROM tasks WHERE id=?',(task,)).fetchone()[0]+1
            started=now()
            expires=(datetime.fromisoformat(started)+timedelta(seconds=seconds)).isoformat(timespec='milliseconds')
            rel=f'tasks/{task}/a{seq}-{uuid4().hex[:10]}'
            t=ticket(self.meta['paper'],self.meta['run'],self.meta['claim'],task,seq,
                     decision['reason'] if decision else spec['objective'],refs,spec['depends'],rel+'/out',
                     dict(seconds=seconds,expires=expires),
                     spec.get('accept','完整可核验 JSON，保留异常和量纲'),
                     spec.get('stop','到期或发现缺失输入立即停止，不再委派'))
            t.update(kind=spec['kind'],job='j-'+uuid4().hex,executor=executor,
                     ticket_path=rel+'/ticket.json',role=spec.get('role','Zergling'))
            if 'receipt_check' in spec:
                t['receipt_check']=spec['receipt_check']
            if decision:
                t['decision']=decision
                for name in ('accept','stop'):
                    if name in decision:
                        t[name]=decision[name]
                self._event('decision',task,attempt=seq,instance=t['instance'],**decision)
            path=_safe_folder(self.base,t['ticket_path'])
            write(path,t)
            (path.parent/'out').mkdir()
            self.db.execute("""INSERT INTO attempts(task,seq,instance,job,executor,started,expires,status,
                   ticket,ticket_hash) VALUES(?,?,?,?,?,?,?,'running',?,?)""",
                   (task,seq,t['instance'],t['job'],executor,started,expires,t['ticket_path'],digest(path)))
            self.db.execute("UPDATE tasks SET status='running',attempt=? WHERE id=?",(seq,task))
            self._event('running',task,attempt=seq,executor=executor,instance=t['instance'],job=t['job'],
                        ticket=t['ticket_path'],expires=expires)
            return t

    def _active(self,task,instance):
        a=self._load_attempt(task)
        if not a or a['status']!='running' or a['instance']!=instance or a['task']!=task:
            raise ValueError('inactive or obsolete instance')
        if now()>=a['expires']:
            raise ValueError('expired lease')
        return a,self._verify(a['ticket'],a['ticket_hash'])

    def resolve(self,t):
        a,issued=self._active(t['task'],t['instance'])
        if canonical(issued)!=canonical(t):
            raise ValueError('modified ticket')
        # Check dependencies and their original attachments before doing work or staging files.
        if issued['depends'] and issued['inputs']!=self._refs(self._specs()[t['task']]):
            raise ValueError('superseded dependencies')
        return {(i.get('name') or i.get('task')):self._verify(i['path'],i['sha256']) for i in issued['inputs']}

    def output_directory(self,t):
        """Validate ticket identity and real directory before any worker writes."""
        self.resolve(t)
        folder=_safe_folder(self.base,t['write_scope'])
        if not folder.is_dir() or folder.resolve()!=folder:
            raise ValueError('write scope changed')
        return folder

    def submit(self,task,instance,*,validate=None,intake_retry=None):
        with self._operation():
            a,t=self._active(task,instance)
            folder=t['write_scope']
            source=checked(self.base,folder+'/delivery.json')
            if source.resolve().parent!=_safe_folder(self.base,folder):
                raise ValueError('unexpected delivery path')
            data=read_numeric(source)
            if (not isinstance(data,dict) or type(data.get('attempt')) is not int or
                    any(data.get(k)!=t[k] for k in ('task','attempt','instance','job','paper','run','claim'))):
                raise ValueError('misrouted delivery')
            if not all(k in data for k in [*FIELDS,'status']) or not data['commands']:
                raise ValueError('incomplete delivery')
            if not isinstance(data['commands'],list) or any(
                    not isinstance(c,dict) or not isinstance(c.get('argv'),list) or not c['argv'] or
                    not all(isinstance(arg,str) for arg in c['argv']) or type(c.get('exit_code')) is not int
                    for c in data['commands']):
                raise ValueError('invalid execution record')
            if not isinstance(data['evidence'],dict) or canonical(data['evidence'].get('inputs'))!=canonical(t['inputs']):
                raise ValueError('unverified input references')
            status=data['status']
            if status not in ('done','failed'):
                raise ValueError('invalid status')
            if (not isinstance(data['artifacts'],list) or 'raw.json' not in data['artifacts'] or
                not all(isinstance(s,str) for s in data['artifacts']) or
                len({s.casefold() for s in data['artifacts']})!=len(data['artifacts'])):
                raise ValueError('invalid artifacts')
            files={}
            for item in data['artifacts']:
                path=checked(self.base/folder,item)
                if not path.resolve().is_relative_to(self.base/folder):
                    raise ValueError('invalid artifact')
                files[item]=digest(path)
            if (files['raw.json']!=data['evidence'].get('raw_sha256') or
                canonical(self._verify(folder+'/raw.json',files['raw.json'],strict=True))!=canonical(data['values'])):
                raise ValueError('unverified raw values')
            # Check all frozen inputs again before promoting output.
            spec=self._specs()[task]
            if t['inputs']!=self._refs(spec):
                raise ValueError('superseded inputs')
            if t.get('receipt_check')!=spec.get('receipt_check'):
                raise ValueError('changed receipt rule')
            if validate is not None:
                validate(t,data,files)
            stamp={}
            if 'receipt_check' in spec:
                from .receipt_checks import verify
                # An optional caller-provided validator cannot replace the rule in the plan.
                if canonical(t)!=canonical(self._verify(a['ticket'],a['ticket_hash'])):
                    raise ValueError('validation changed ticket')
                stamp['receipt_check']=verify(self,t,data)
                if (canonical(data)!=canonical(read_numeric(source)) or
                        any(digest(checked(self.base/folder,n))!=s for n,s in files.items())):
                    raise ValueError('staged measurement changed during numerical check')
            if intake_retry is not None:
                if t['kind']!='native_review' or validate is None or intake_retry['staged_sha256']!=digest(source):
                    raise ValueError('invalid resumed intake')
            canonical(data)
            official=f"results/{task}/{a['seq']}-{uuid4().hex[:10]}.json"
            path=_safe_folder(self.base,official)
            write(path,dict(delivery=data,artifact_hashes=files,ticket_hash=a['ticket_hash'],
                            received=now(),source=folder+'/delivery.json',**stamp))
            if now()>=a['expires']:
                raise ValueError('expired during check')
            self.db.execute('UPDATE attempts SET status=?,ended=?,artifact=?,digest=? WHERE instance=?',
                            (status,now(),official,digest(path),instance))
            self.db.execute('UPDATE tasks SET status=? WHERE id=?',(status,task))
            self._event(status,task,attempt=a['seq'],artifact=official,sha256=digest(path),
                        anomalies=data['anomalies'],next=data['next'],
                        **({'intake_retry':intake_retry} if intake_retry is not None else {}))
            self._refresh()
            return official

    def recover(self,dead_instance=None,*,reason=None):
        # Only use an explicit instance after independently confirming its worker has exited.
        if reason is not None and (not dead_instance or not isinstance(reason,str) or not reason.strip()):
            raise ValueError('a specific exit explanation requires the confirmed instance')
        caught=[]
        with self._operation():
            for a in self.db.execute("SELECT * FROM attempts WHERE status='running' AND obsolete=0").fetchall():
                if a['expires']>now() and a['instance']!=dead_instance:
                    continue
                self.db.execute("UPDATE attempts SET status='interrupted',ended=? WHERE instance=?",
                                (now(),a['instance']))
                self.db.execute("UPDATE tasks SET status='interrupted' WHERE id=?",(a['task'],))
                self._event('interrupted',a['task'],instance=a['instance'],attempt=a['seq'],
                            executor=a['executor'],
                            trigger='confirmed_worker_exit' if a['instance']==dead_instance else 'lease_expired',
                            reason=(reason or 'operator confirmed worker exit') if a['instance']==dead_instance
                                    else 'lease expired')
                caught.append(a['task'])
            self._refresh()
            if caught:
                self._check_ledger()
        return caught

    def retry(self,task,reason):
        with self._operation():
            if self._status().get(task) not in ('interrupted','failed'):
                raise ValueError('only interrupted or failed tasks may retry')
            self._invalidate(self._specs(),[task],reason)
            self._event('retry',task,reason=reason)
            self._refresh()
            self._check_ledger()

    def result(self,task):
        # A caller inside _refresh is still building a transaction, which may
        # have several pending transitions before it can be replayed.
        if self.db.in_transaction:
            return self._result(task)
        with self._operation():
            return self._result(task)

    def _result(self,task):
        a=self._load_attempt(task)
        if a is None or not a['artifact']:
            raise ValueError('no current result')
        return self._verified_delivery(a)

    def snapshot(self):
        with self.tx():
            return self._snapshot()

    def _snapshot(self):
        if self.db.execute("""SELECT 1 FROM tasks t WHERE t.attempt IS NOT
                (SELECT coalesce(max(seq),0) FROM attempts WHERE task=t.id) LIMIT 1""").fetchone():
            raise ValueError('ledger: current attempt pointer')
        events=[{**dict(r),'detail':parse_numeric(r['detail'])} for r in
                self.db.execute('SELECT * FROM events ORDER BY id')]
        return dict(**self.meta,tasks=self._specs(),status=self._status(),inputs=self._inputs(),
                    attempts=[dict(r) for r in self.db.execute('SELECT * FROM attempts ORDER BY rowid')],
                    events=events)

    @classmethod
    def inspect_image(cls,body):
        """Read a serialized local queue without creating files or running jobs."""
        queue=cls.__new__(cls)
        queue.db=sqlite3.connect(':memory:',isolation_level=None)
        try:
            queue.db.deserialize(body)
            queue.db.row_factory=sqlite3.Row
            queue.db.execute('PRAGMA trusted_schema=OFF')
            queue.db.execute('PRAGMA query_only=ON')
            # Only the expected durable tables participate in replay.
            names={row[0] for row in queue.db.execute(
                "SELECT name FROM sqlite_schema WHERE type='table' AND sql LIKE 'CREATE TABLE %'")}
            if names!={'meta','tasks','attempts','events','inputs'}:
                raise ValueError('unrecognized queue schema')
            if queue.db.execute('PRAGMA quick_check').fetchone()[0]!='ok':
                raise ValueError('invalid SQLite image')
            meta,=queue.db.execute('SELECT * FROM meta')
            queue.meta=dict(meta)
            return queue._snapshot()
        except sqlite3.Error as exc:
            raise ValueError('unreadable SQLite image') from exc
        finally:
            queue.close()

    def verify(self,state=None,*,before=None):
        """Verify all generations. Optionally compare to a trusted earlier snapshot."""
        from .ledger import replay
        if state is None:
            try:
                state=self.snapshot()
            except ValueError as exc:
                return [str(exc)]
        errors=[]
        for event in state['events']:
            if event['kind']!='input':
                continue
            try:
                item=event['detail']
                self._verify(item['path'],item['sha256'])
            except (ValueError,OSError,KeyError,TypeError) as e:
                errors.append(str(e))
        for a in state['attempts']:
            try:
                t=self._verify(a['ticket'],a['ticket_hash'])
                for item in t['inputs']:
                    self._verify(item['path'],item['sha256'])
                if a['artifact']:
                    self._verified_delivery(a)
            except (ValueError,OSError,KeyError) as e:
                errors.append(str(e))
        if not errors:
            try:
                replay(state,lambda p:read(checked(self.base,p)),before=before)
            except (ValueError,KeyError,OSError,TypeError,IndexError) as exc:
                errors.append(str(exc))
        return errors
