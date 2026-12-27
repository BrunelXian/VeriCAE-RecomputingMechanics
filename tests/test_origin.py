"""Verify the difference between a measured failure, a live lease and stale numerical content."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from fractions import Fraction as Q
import unittest
from src import origin as o,fold,origin_precision as narrow
from src.dispatch import read
from src.hatchery import Hatchery


class Direction(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Rebuild all reference, trial and follow-up receipts in this fresh queue.
        tmp=cls.enterClassContext(TemporaryDirectory())
        cls.base=o.setup('origin-fixture',Path(tmp))
        with Hatchery(cls.base) as h:
            o.run(h,'all')
        cls.state=Hatchery.inspect_image((cls.base/'state.sqlite').read_bytes())
        cls.records={a['task']:read(cls.base/a['artifact']) for a in cls.state['attempts']}

    def test_real_inputs_are_bound(self):
        o.audit_receipts(self.state,lambda key:read(self.base/key))
        self.assertEqual(o.outcome(self.state,'all')['exit_code'],0)
        self.assertEqual(o.outcome(self.state,'all')['counts'],dict(done=28,failed=8))

    def test_pending_is_not_complete(self):
        s=deepcopy(self.state)
        for status in ['running','interrupted','blocked','waiting','ready']:
            s['status']['reverse_compare_a_117']=status
            self.assertEqual(o.outcome(s,'all')['exit_code'],3)
        self.assertEqual(o.outcome(s,'schedule')['exit_code'],0)
        s['status']['reverse_compare_a_117']='failed'
        self.assertEqual(o.outcome(s,'all')['exit_code'],1)
        s['status']['reverse_compare_a_117']='skipped'
        with self.assertRaisesRegex(ValueError,'skipping'):
            o.outcome(s,'all')

    def test_missing_followup(self):
        s=deepcopy(self.state)
        for name in ('tasks','status'):
            s[name].pop('reverse_compare_b_119')
        self.assertEqual(o.outcome(s,'initial')['exit_code'],0)
        self.assertEqual(o.outcome(s,'all')['exit_code'],3)

    def test_wrong_parameter_with_valid_parent(self):
        with self.assertRaisesRegex(ValueError,'predecessor'):
            o.validate_values(o.NEW,[self.records['compare_b_119']],
                             self.records['reverse_compare_c_119']['delivery'])

    def test_wrong_first_root_even_when_fifth_correct(self):
        source=self.records['compare_b_117']
        item=deepcopy(self.records['reverse_compare_b_117']['delivery'])
        o.validate_values(o.NEW,[source],item,rebuild=True)
        item['values']['trial']['z'][0]=self.records['reverse_compare_c_117']['delivery']['values']['trial']['z'][0]
        with self.assertRaisesRegex(ValueError,'incorrect reverse root'):
            o.validate_values(o.NEW,[source],item,rebuild=True)

    def test_incorrect_status(self):
        t=self.records['trial_a_117']
        r=self.records['reference_a']
        d=dict(self.records['compare_a_117']['delivery'],status='done')
        with self.assertRaisesRegex(ValueError,'disposition'):
            o.validate_values(o.COMPARE,[t,r],d)

    def test_protocol_and_blind_cohort(self):
        plan,cases=o.case(o.ROOT)
        self.assertEqual(plan['mode'],5)
        self.assertEqual(set(cases)-set(read(o.ROOT/o.BLIND)['models']),{'a'})
        for m in cases.values():
            self.assertEqual({k:v for k,v in m.items() if k!='bodyR'},
                {k:v for k,v in plan['model']['params'].items() if k!='bodyR'})

    def test_equal_reals_on_half_grid_not_assigned(self):
        self.assertNotIn(1,narrow.same_rounding((Q(15,100),Q(15,100))))
        self.assertIn(2,narrow.same_rounding((Q(15,100),Q(15,100))))

    def test_threshold_is_internal(self):
        d=fold.calculate(read(o.ROOT/fold.PLAN)['model']['params'])
        lo,hi=fold.neighbors(tuple(map(Q,d['mu'])),12)
        self.assertEqual((lo,hi),(Q('0.838458871508'),Q('0.838458871509')))
        self.assertGreater(Q(d['jump_lower']),15)
        self.assertLess(Q(d['continuous_difference'][1]),Q('2e-13'))
        with self.assertRaisesRegex(ValueError,'touch'):
            fold.neighbors((lo,hi),12)

    def test_local_rank_change(self):
        p=read(o.ROOT/fold.PLAN)['model']['params']
        f,g,w=fold.pieces(p)
        proof=fold.regions(f,g,w)
        self.assertEqual(proof['middle']['W']['variations'],1)
        self.assertEqual(proof['higher']['G']['variations'],0)
        self.assertEqual(proof['lower']['descartes'][0]['variations'],4)
        with self.assertRaises(ValueError):
            fold.regions(f,g,tuple(-x for x in w))


if __name__=='__main__':
    unittest.main()
