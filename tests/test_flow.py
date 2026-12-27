"""Regression cases prompted by the v04 independent engineering review."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import zipfile

from src import bundle,cli,study
from src.dispatch import read
from src.study import step

ROOT=Path(__file__).resolve().parents[1]


class Flow(unittest.TestCase):
    def setUp(self):
        self.case=read(ROOT/'inputs/B01.json')
        (ROOT/'tmp').mkdir(exist_ok=True)
        self.root=Path(self.enterContext(TemporaryDirectory(dir=ROOT/'tmp')))
        self.h=self.enterContext(study.create_static(self.root,self.case,self.model(q=2),'test'))

    def model(self,**kw):
        return dict(n=self.case['n'],params={**self.case['params'],**kw})

    def test_incompatible_legacy_role_is_blocked(self):
        h=self.h
        spec=step('inspect','formula','other work',['protocol'])
        with self.assertRaisesRegex(ValueError,'incompatible beam role'):
            h.plan([spec],'not a check',validate=study.validate_roles)
        self.assertNotIn('inspect',h.snapshot()['tasks'])
        # A v04 queue could contain this user-defined task and the wrong downstream branch.
        h.plan([spec,step('rebuild','correct','override',['protocol'],['inspect']),
                step('recheck','contrast','verify',['protocol'],['reference','rebuild'])],'v04')
        with self.assertRaisesRegex(ValueError,'incompatible beam role'):
            study.work_ready(h)
        with self.assertRaisesRegex(ValueError,'incompatible beam role'):
            study.reconcile(h)
        self.assertFalse(h.snapshot()['attempts'])
        h.put('model',self.model(),'restore')
        with self.assertRaisesRegex(ValueError,'incompatible beam role'):
            study.work_ready(h)
        log=io.StringIO()
        with redirect_stdout(log):
            self.assertEqual(cli.main(['verify',str(h.base)]),1)
        self.assertTrue(json.loads(log.getvalue())['errors'])

    def test_revision_changes_reason_and_resets_descendants(self):
        h=self.h
        study.work_ready(h)
        self.assertTrue(study.react(h))
        study.work_ready(h)
        self.assertTrue(study.reconcile(h))
        self.assertEqual(h.result('inquiry')['values']['inferred_q_ratio'],2)
        h.put('model',self.model(b=40,h=20),'swap geometry')
        self.assertEqual(study.work_ready(h)['recheck'],'done')
        dec=[e['detail'] for e in h.snapshot()['events'] if e['kind']=='decision']
        self.assertEqual([(d['comparison_attempt'],d['branch']) for d in dec],
                         [(1,'equilibrium'),(2,'compliance')])
        for d in dec:
            self.assertEqual(d['comparison_attempt'],d['evidence'][0]['version'])
        affected=h.put('model',self.model(),'restore')
        self.assertEqual(set(affected),{'compare','solve','inquiry','inspect','rebuild','recheck'})
        status=study.work_ready(h)
        self.assertEqual(status['compare'],'done')
        self.assertEqual({status[k] for k in ('inquiry','inspect','rebuild','recheck')},{'skipped'})
        self.assertEqual(h.result('reference')['attempt'],1)
        with self.assertRaises(ValueError):
            h.result('recheck')
        self.assertEqual(h.verify(),[])

    def test_manual_work_not_claimed(self):
        h=self.h
        h.plan([step('extern','operator','independent review',['model'])],'outside')
        self.assertEqual(study.work_ready(h)['extern'],'ready')
        t=study.claim_task(h,'extern','operator')
        with self.assertRaisesRegex(ValueError,'external worker required'):
            study.work(h,t)
        self.assertEqual(h.snapshot()['status']['extern'],'running')
        self.assertTrue(h.resolve(t))
        self.assertFalse(list(h.output_directory(t).iterdir()))

    def external_attachment(self,filename):
        h=self.h
        h.plan([step('external','operator','record notes',['model'])],'attachment test')
        t=study.claim_task(h,'external','operator')
        out=h.output_directory(t)
        (out/filename).write_text('synthetic balance record',encoding='utf8')
        r=study.response(dict(force=2000),'synthetic data','N')
        study.record(h,t,r,['test fixture'],0,[filename])
        return t

    def test_unapproved_attachment_fails_closed(self):
        self.external_attachment('balance.other')
        dest=self.root/'snapshot.zip'
        with self.assertRaisesRegex(ValueError,'balance.other'):
            bundle.export(self.h.base,dest)
        self.assertFalse(dest.exists())

    def test_registered_data_required_even_if_manifest_self_consistent(self):
        t=self.external_attachment('balance.log')
        dest=self.root/'allowed.zip'
        bundle.export(self.h.base,dest)
        with zipfile.ZipFile(dest) as z:
            key='runs/B01/test/'+t['write_scope']+'/balance.log'
            self.assertIn(key,z.namelist())
            files={f:z.read(f) for f in z.namelist() if f not in (key,bundle.MANIFEST)}
        with self.assertRaisesRegex(ValueError,'balance.log'):
            bundle.pack(self.root/'incomplete.zip',files)


if __name__=='__main__':
    unittest.main()
