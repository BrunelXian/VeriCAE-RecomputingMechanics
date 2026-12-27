"""Regression tests for a failure that can mean either two or four distinct roots."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from src import cluster as c
from src.ledger import replay
from src.hatchery import Hatchery


class Cluster(unittest.TestCase):
    def setUp(self):
        root=c.ROOT/'tmp'
        root.mkdir(exist_ok=True)
        tmp=Path(self.enterContext(TemporaryDirectory(dir=root)))
        self.h=h=self.enterContext(Hatchery(c.setup('cluster',parent=tmp)))
        c.run(h)
        self.assertEqual(c.schedule(h),2)
        self.assertEqual(c.schedule(h),0)

    def test_direct_claim_requires_observation(self):
        h=self.h
        before=h.snapshot()
        with self.assertRaisesRegex(ValueError,'failure decision'):
            h.claim('resolve_scan_low')
        def fake(*args):
            return dict(c.explain(*args),observation=None)
        with self.assertRaisesRegex(ValueError,'failure decision'):
            h.claim('resolve_scan_low',describe=fake)
        self.assertEqual(before,h.snapshot())
        c.refine(h)
        self.assertEqual(len(h.result('resolve_scan_low')['values']['roots']),4)
        self.assertEqual(len(h.result('resolve_scan_high')['values']['roots']),2)
        self.assertNotIn('resolve_scan_control',h.snapshot()['tasks'])
        prev=h.snapshot()
        c.refine(h)
        self.assertEqual(prev,h.snapshot())

    def test_only_current_measurements_after_revision(self):
        h=self.h
        c.refine(h)
        h.put('low',dict(mu='0.262',gamma='0.01'))
        c.run(h)
        c.refine(h)
        self.assertEqual(h.snapshot()['status']['resolve_scan_low'],'skipped')
        h.put('low',dict(mu=c.read(c.ROOT/c.CFG)['params']['high'],gamma='0.01'))
        c.run(h)
        c.refine(h)
        state=h.snapshot()
        key='resolve_scan_low'
        decisions=[e['detail'] for e in state['events'] if e['kind']=='decision' and e['task']==key]
        self.assertEqual([r['evidence'][0]['version'] for r in decisions],[1,3])
        self.assertEqual(len(h.result(key)['values']['roots']),2)
        self.assertEqual([a['seq'] for a in state['attempts'] if a['task']=='scan_control'],[1])
        invalid=deepcopy(state)
        plan=next(e['detail'] for e in invalid['events'] if e['kind']=='plan'
                  and e['detail']['added'][0]['id']==key)
        plan['evidence'].update(attempt=3,sha256=decisions[-1]['evidence'][0]['sha256'])
        with self.assertRaisesRegex(ValueError,'failure citation at plan time'):
            replay(invalid)
        self.assertTrue(h.verify(invalid))
        decisions[-1]['observation']='different cause'
        self.assertIn('failure observation',str(h.verify(state)))
        self.assertFalse(h.verify())

    def test_plan_cause_cannot_match_an_unrelated_field(self):
        h=self.h
        for historical in [False,True]:
            state=h.snapshot()
            key='resolve_scan_low'
            plan=next(e['detail'] for e in state['events'] if e['kind']=='plan'
                      and e['detail']['added'][0]['id']==key)
            if historical:
                state['tasks'][key].pop('observed_field')
                plan['added'][0].pop('observed_field')
            self.assertFalse(h.verify(state))
            for wrong in (56,None,'different'):
                plan['evidence']['cause']=wrong
                self.assertIn('wrong cited observation',str(h.verify(state)))
            plan['evidence'].pop('cause')
            self.assertIn('incomplete failure citation',str(h.verify(state)))


if __name__=='__main__':
    unittest.main()
