"""Stopping rule, tight physical windows and receipt-level regression."""
from copy import deepcopy
from fractions import Fraction as Q
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest
from src import adaptive as a,adaptive_check as ac,screen,guard,guard_all,ritz
from src.dispatch import read
from src.hatchery import Hatchery
from src.ordercheck import EPS


class PhysicalAdmission(unittest.TestCase):
    def setUp(self):
        self.plan=read(a.ROOT/guard.PLAN)
        self.model=self.plan['models'][0]
        self.params=self.model['params']
        self.rule=a.parameters()[1]

    def test_three_steps_do_not_guarantee_accuracy(self):
        d=guard.calculate(self.params,self.plan)
        self.assertEqual((d['first'],d['accepted']),(33,35))
        self.assertEqual([c['result'] for c in d['candidates']],['too_low','too_low','pass'])
        self.assertEqual(d['history'][-1]['p'],35)
        self.assertEqual(d,read(a.ROOT/'tests/fixtures/known_primary.json'))

    def test_numerical_rejection_both_directions(self):
        matrix=ritz.assemble(self.params,16)
        for mid,want in [('26.9437802','too_low'),('26.9437817','pass'),('26.943783','too_high')]:
            pair=(Q(mid),Q(mid)+Q('1e-12'))
            status,proof=guard.certify(pair,EPS,2,[16],lambda n:matrix)
            self.assertEqual(status,want)
            self.assertEqual(ac.check_counts(pair,2,proof,[16]),want)

    def test_indecisive_pivots_stay_open(self):
        pair=Q(26),Q(26)
        with patch('src.guard.ritz.signature',side_effect=ArithmeticError('zero pivot')):
            status,proof=guard.certify(pair,EPS,2,[12,16],lambda n:None)
        self.assertEqual(status,'unknown')
        self.assertEqual(ac.check_counts(pair,2,proof,[12,16]),status)
        with self.assertRaisesRegex(ValueError,'early'):
            ac.check_counts(pair,2,proof[:-1],[12,16])

    def test_tail_zero_is_not_a_certificate(self):
        small=ritz.assemble(self.params,12)
        with self.assertRaisesRegex(ArithmeticError,'tail bound'):
            ritz.signature(small,Q('241.5'),'Omega',True)
        medium=ritz.assemble(self.params,16)
        self.assertEqual(ritz.signature(medium,Q('241.5'),'Omega',True).count('-'),4)

    def test_swapped_window_endpoints(self):
        pair=Q('26.94378171'),Q('26.94378172')
        _,proof=guard.certify(pair,EPS,2,[16],lambda n:ritz.assemble(self.params,n))
        proof[0]['queries'][0]['omega']=str(pair[0]-EPS)
        with self.assertRaisesRegex(ValueError,'endpoint'):
            ac.check_counts(pair,2,proof,[16])

    def test_streak_resets_on_gap(self):
        data={i:dict(small=True,unchanged=i==4) for i in (4,5,7,8,9)}
        self.assertEqual(screen.choose(data,128),
                  dict(first=4,changed=5,three=9,three_changed=9,last=None))

    def test_set_inclusion_not_midpoint(self):
        y=Q(20)
        self.assertEqual(screen.classify((y,y+EPS),(y,y))[1],'compatible')
        self.assertEqual(screen.classify((y+EPS,y+2*EPS),(y,y))[1],'unresolved')
        self.assertEqual(screen.classify((y+2*EPS,y+3*EPS),(y,y))[1],'different')

    def test_only_one_uncovered_rank(self):
        d=a.solve(self.model,self.rule,[2],True)
        self.assertEqual(set(d['chosen']),{'2'})
        self.assertFalse(d['missing'])
        self.assertEqual(ac.check_values(d,self.model,self.rule,[2],True),d['chosen'])
        d['chosen']['2']['rank']=1
        with self.assertRaises(ValueError):
            ac.check_values(d,self.model,self.rule,[2],True)

    def test_wrong_rank_unavailable(self):
        for ranks in ([],[2,1],[4],[0],[1,1]):
            with self.assertRaisesRegex(ValueError,'invalid ranks'):
                a.solve(self.model,self.rule,ranks,True)

    def test_no_unearned_switch(self):
        with self.assertRaisesRegex(ValueError,'no measured gaps'):
            a.assignment(a.RETRY,[dict(delivery=dict(status='done',values={}))])

    def test_missing_order_at_budget(self):
        rule=dict(self.rule,orders=[3,6])
        d=a.solve(self.model,rule,[2],False)
        self.assertEqual(d['missing'],[2])
        self.assertEqual(d['last'],6)
        self.assertFalse(d['chosen'])

    def test_wrong_alternate_kind_is_not_a_retry(self):
        root=Path(self.enterContext(TemporaryDirectory()))
        src=a.setup('wrong-kind',parent=root)
        with Hatchery(src) as h:
            self.assertEqual(a.batch(h,a.INITIAL,1),1)
            state=h.snapshot()
        load=lambda k:read(src/k)
        altered=deepcopy(state)
        altered['tasks']['right_q6g05_primary']=dict(state['tasks']['q1g01_primary'],id='right_q6g05_primary')
        with self.assertRaisesRegex(ValueError,'unguarded follow-up'):
            a.verify_scope(altered,load)
        with self.assertRaisesRegex(ValueError,'different numerical source'):
            a.verify_scope(state,load,expected_source={})
        test=dict(state['attempts'][0])
        def empty(key):
            item=load(key)
            if key==test['artifact']:
                item['delivery']['values']={}
            return item
        with self.assertRaisesRegex(ValueError,'empty'):
            a.verify_scope(state,empty)

    def test_argument_array_is_a_complete_record(self):
        from src.host import validate_delivery
        t=dict(paper='P01',run='fixture',claim='audit',task='check',attempt=1,instance='fixture')
        d=dict(**t,status='done',commands=[dict(argv=['audit','fixture'],exit_code=0)],
               method='fixture',artifacts=[],values=[1],units='1',evidence=[],anomalies=[],
               gaps=[],assumptions=[],hypothesis='fixture',next='review')
        self.assertEqual(validate_delivery(t,d),'done')
        for value in (None,[],[''],[False],{},'bad',['ok',42]):
            with self.assertRaisesRegex(ValueError,'command and exit'):
                validate_delivery(t,dict(d,commands=[dict(argv=value,exit_code=0)]))

    def test_changed_model_must_be_labelled(self):
        folder=a.ROOT/'tmp'
        folder.mkdir(exist_ok=True)
        with TemporaryDirectory(dir=folder) as temp:
            base=a.setup('check',parent=Path(temp))
            with Hatchery(base) as h:
                check=lambda revised:a.verify_scope(h.snapshot(),lambda rel:read(base/rel),revised=revised)
                self.assertFalse(check(False))
                changed='q1g01_both'
                model=a.parameters()[0][changed]
                h.put('model_'+changed,dict(model,modes=1))
                with self.assertRaisesRegex(ValueError,'changed model'):
                    check(False)
                self.assertEqual(check(True),[changed])
                h.put('method',dict(self.rule,epsilon='0.1'))
                with self.assertRaisesRegex(ValueError,'protocol'):
                    check(True)


if __name__=='__main__':
    unittest.main()
