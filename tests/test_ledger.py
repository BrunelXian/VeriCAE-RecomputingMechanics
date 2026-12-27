"""Conflicts that file checksums alone cannot catch."""
from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest
import zipfile

from src import study,bundle,ledger,cli
from src.dispatch import read,write,digest

ROOT=Path(__file__).resolve().parents[1]


class Ledger(unittest.TestCase):
    def setUp(self):
        (ROOT/'tmp').mkdir(exist_ok=True)
        self.root=Path(self.enterContext(TemporaryDirectory(dir=ROOT/'tmp')))
        self.case=read(ROOT/'inputs/B01.json')
        self.model=dict(params=self.case['params'],n=4)
        self.h=self.enterContext(study.create_static(self.root,self.case,self.model,'branch'))
        self.dest=self.root/'out.zip'

    def archived(self):
        bundle.export(self.h.base,self.dest)
        with zipfile.ZipFile(self.dest) as z:
            return {n:z.read(n) for n in z.namelist() if n!=bundle.MANIFEST}

    def test_detect_state_or_event_loss(self):
        h=self.h
        study.work_ready(h)
        def check(mutate):
            s=deepcopy(h.snapshot())
            mutate(s)
            self.assertTrue(h.verify(s))
        check(lambda x:x['status'].update(solve='running'))
        check(lambda x:x['events'].pop(1))
        check(lambda x:x['events'][0]['detail'].update(version=8))
        check(lambda x:x['attempts'][0].update(seq=5))
        check(lambda x:x['attempts'][1].update(obsolete=1))
        check(lambda x:x['tasks']['solve']['uses'].clear())
        check(lambda x:x['attempts'][0].update(job=x['attempts'][1]['job']))

    def test_bundle_excludes_unregistered_evidence(self):
        h=self.h
        stale=study.claim_task(h,'solve')
        staged=stale['write_scope']+'/raw.json'
        write(h.base/staged,{'value':'not approved'})
        h.recover(stale['instance'])
        h.retry('solve','fixture')
        study.work_ready(h)
        extra=['tasks/solve/orphan/ticket.json','inputs/model/aborted.json','results/solve/abc.json']
        for rel in extra:
            write(h.base/rel,{'marker':'orphan'})
        payload=self.archived()
        scope=json.loads(payload['RUN_SCOPE.json'])
        roles={item['path']:item['role'] for item in scope['excluded']}
        self.assertEqual(roles[staged],'staged')
        for name in extra:
            self.assertEqual(roles[name],'unregistered')
        for rel in [staged,*extra]:
            self.assertTrue((h.base/rel).exists())
            self.assertNotIn('runs/B01/branch/'+rel,payload)
        payload['runs/B01/branch/'+extra[0]]=b'{}'
        with self.assertRaisesRegex(ValueError,'committed evidence'):
            bundle.pack(self.root/'bad.zip',payload)

    def test_db_substitution(self):
        h=self.h
        study.work_ready(h)
        payload=self.archived()
        h.put('model',{**self.model,'n':8})
        payload['runs/B01/branch/state.sqlite']=h.db.serialize()
        with self.assertRaisesRegex(ValueError,'database and index'):
            bundle.pack(self.root/'wrong.zip',payload)

    def test_replaced_inputs_retained(self):
        h=self.h
        old=h.snapshot()['inputs']['model']['path']
        h.put('model',{**self.model,'n':6})
        new=h.snapshot()['inputs']['model']['path']
        with redirect_stdout(io.StringIO()) as log:
            self.assertEqual(cli.main(['inventory',str(h.base)]),0)
        info=json.loads(log.getvalue())
        self.assertIn(old,info['included'])
        self.assertIn(new,info['included'])
        self.assertNotEqual(old,new)
        self.assertEqual(h.verify(),[])
        files=self.archived()
        self.assertIn('runs/B01/branch/'+old,files)

    def test_do_not_promote_superseded_worker(self):
        h=self.h
        old=study.claim_task(h,'solve')
        h.put('model',{**self.model,'n':12})
        study.work_ready(h)
        self.assertEqual(h.verify(),[])
        self.assertEqual(ledger.replay(h.snapshot())['obsolete'],1)
        self.assertNotEqual(h.result('solve')['instance'],old['instance'])

    def test_link_old_source_and_recheck_repacked_manifest(self):
        old=self.root/'local/versions/v1/solver.py'
        old.parent.mkdir(parents=True)
        old.write_text('# test-only historical calculation',encoding='utf8')
        sha=digest(old)
        t=study.claim_task(self.h,'reference')
        study.record(self.h,t,study.response(dict(v=3),'test','mm'),['fixture'],0,source={'solver.py':sha})
        attach=bundle.attach_sources
        def local(payload,state,load):
            with patch.object(bundle,'ROOT',self.root):
                return attach(payload,state,load)
        with patch.object(bundle,'attach_sources',side_effect=local):
            payload=self.archived()
        registry=json.loads(payload['RUN_SOURCES.json'])
        self.assertEqual(registry['summary'],dict(missing=0,versions=1,references=1,undeclared=0))
        path=registry['versions'][sha]['path']
        self.assertEqual(payload[path],old.read_bytes())
        payload[path]=b'# replaced'
        with self.assertRaisesRegex(ValueError,'source registry'):
            bundle.pack(self.root/'wrongsource.zip',payload)
        del payload[path]
        with self.assertRaisesRegex(ValueError,'source registry'):
            bundle.pack(self.root/'missing.zip',payload)
        del payload['RUN_SOURCES.json']
        with self.assertRaisesRegex(ValueError,'source registry'):
            bundle.pack(self.root/'noregistry.zip',payload)

    def test_unavailable_source_stays_explicit(self):
        t=study.claim_task(self.h,'reference')
        study.record(self.h,t,study.response(dict(v=3),'test','mm'),['fixture'],0,source={'solver.py':'f'*64})
        reg=json.loads(self.archived()['RUN_SOURCES.json'])
        self.assertIsNone(reg['versions']['f'*64]['path'])
        self.assertEqual(reg['summary']['missing'],1)
